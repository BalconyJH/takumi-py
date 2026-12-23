//! `NativeRenderer`, the extension's entry point. Its methods read and validate their
//! inputs while holding the GIL, then run the pipeline without it.

use std::sync::{Arc, Mutex, MutexGuard, RwLock, RwLockWriteGuard};

use pyo3::{Bound, Py, PyAny, PyRef, PyResult, Python, prelude::*, types::PyBytes};
use std::collections::HashMap;
use takumi::prelude::{FontSource, Fonts, Node};
use takumi_core::resources::cache::{CacheKindStats, CacheOptions};

use crate::{
  encode::{self, AnimationEncoder, ImageEncoding},
  errors::RenderError,
  fonts::{self, FontCache, FontInput},
  measure::{drop_measured_node, measured_node_to_py},
  nodes::CompiledNode,
  pipeline::Resources,
  raster::RasterImage,
  settings::RenderSettings,
  stack,
  stylesheets::{self, CompiledStyleSheet},
  validate,
};

type Scenes<'py> = Vec<(PyRef<'py, CompiledNode>, u32)>;

#[pyclass(module = "takumi_py._core")]
pub struct NativeRenderer {
  resources: Resources,
  load_default_fonts: bool,
}

#[pymethods]
impl NativeRenderer {
  #[new]
  #[pyo3(signature = (*, load_default_fonts=true, fonts=None, cache_max_bytes=None, font_cache_max_bytes=None))]
  pub fn new(
    load_default_fonts: bool,
    fonts: Option<Vec<Bound<'_, PyAny>>>,
    cache_max_bytes: Option<u64>,
    font_cache_max_bytes: Option<u64>,
  ) -> PyResult<Self> {
    let fonts = fonts
      .unwrap_or_default()
      .iter()
      .map(FontInput::from_py)
      .collect::<PyResult<Vec<_>>>()?;

    let mut font_store = fonts::initial_fonts(load_default_fonts)?;
    let mut font_cache = FontCache::new(font_cache_max_bytes);
    for font in fonts {
      drop(font.register(&mut font_store, &mut font_cache, None, true)?);
    }

    Ok(Self {
      resources: Resources {
        fonts: Arc::new(RwLock::new(font_store)),
        font_cache: Arc::new(Mutex::new(font_cache)),
        resource_cache: CacheOptions::builder()
          .max_bytes(cache_max_bytes.unwrap_or(CacheOptions::DEFAULT_MAX_BYTES))
          .build(),
      },
      load_default_fonts,
    })
  }

  pub fn cache_stats(&self) -> HashMap<&'static str, HashMap<&'static str, u64>> {
    let stats = self.resources.resource_cache.stats();
    let kind = |s: CacheKindStats| {
      HashMap::from([
        ("current", s.current),
        ("hits", s.hits),
        ("misses", s.misses),
        ("evictions", s.evictions),
      ])
    };
    HashMap::from([
      (
        "memory",
        HashMap::from([
          ("current", stats.memory.current),
          ("high", stats.memory.high),
        ]),
      ),
      ("images", kind(stats.images)),
      ("glyphs", kind(stats.glyphs)),
    ])
  }

  pub fn compile_node(&self, node: Bound<'_, PyAny>) -> PyResult<CompiledNode> {
    CompiledNode::from_mapping(node)
  }

  #[pyo3(signature = (html, *, presets="chromium", tailwind_property=None, max_depth=None))]
  pub fn compile_html(
    &self,
    py: Python<'_>,
    html: &str,
    presets: &str,
    tailwind_property: Option<String>,
    max_depth: Option<usize>,
  ) -> PyResult<CompiledNode> {
    CompiledNode::from_html(py, html, presets, tailwind_property, max_depth)
  }

  pub fn compile_stylesheet(&self, py: Python<'_>, css: &str) -> PyResult<CompiledStyleSheet> {
    stylesheets::compile_stylesheet(py, css, true)
  }

  pub fn compile_stylesheet_lossy(
    &self,
    py: Python<'_>,
    css: &str,
  ) -> PyResult<CompiledStyleSheet> {
    stylesheets::compile_stylesheet(py, css, false)
  }

  pub fn compile_keyframes(&self, keyframes: Bound<'_, PyAny>) -> PyResult<CompiledStyleSheet> {
    CompiledStyleSheet::keyframes(keyframes)
  }

  pub fn register_font(&self, font: Bound<'_, PyAny>) -> PyResult<Vec<String>> {
    let font = FontInput::from_py(&font)?;
    let mut fonts = self.write_fonts()?;
    font.register(&mut fonts, &mut *self.lock_font_cache()?, None, true)
  }

  pub fn register_fonts(&self, fonts: Vec<Bound<'_, PyAny>>) -> PyResult<Vec<String>> {
    let fonts = fonts
      .iter()
      .map(FontInput::from_py)
      .collect::<PyResult<Vec<_>>>()?;
    let mut font_store = self.write_fonts()?;
    let mut font_cache = self.lock_font_cache()?;
    let mut registered = Vec::new();
    for font in fonts {
      registered.extend(font.register(&mut font_store, &mut font_cache, None, true)?);
    }
    Ok(registered)
  }

  pub fn cache_font(&self, font: Bound<'_, PyAny>, key: &str) -> PyResult<Vec<String>> {
    let font = FontInput::from_py(&font)?;
    let mut fonts = self.write_fonts()?;
    font.register(&mut fonts, &mut *self.lock_font_cache()?, Some(key), false)
  }

  #[pyo3(signature = (key, pin=false))]
  pub fn cached_fonts(&self, key: &str, pin: bool) -> PyResult<Option<Vec<String>>> {
    Ok(
      self
        .lock_font_cache()?
        .lookup(key, pin)
        .map(fonts::family_names),
    )
  }

  pub fn unregister_font(&self, family: &str) -> PyResult<bool> {
    let mut fonts = self.write_fonts()?;
    let removed = fonts.unregister_family(family);
    self.lock_font_cache()?.forget(family);
    Ok(removed)
  }

  pub fn clear_fonts(&self) -> PyResult<()> {
    let font_store = fonts::initial_fonts(self.load_default_fonts)?;
    let mut fonts = self.write_fonts()?;
    *fonts = font_store;
    self.lock_font_cache()?.clear();
    Ok(())
  }

  pub fn load_font_file(&self, py: Python<'_>, url: String, data: &[u8]) -> PyResult<()> {
    let data = data.to_vec();
    py.detach(move || {
      let (source, _) = FontSource::from(data)
        .into_decoded()
        .map_err(|error| crate::errors::FontError::new_err(error.to_string()))?;
      self
        .write_fonts()?
        .load_font_file(url, source)
        .map_err(|error| crate::errors::FontError::new_err(error.to_string()))
    })
  }

  pub fn forget_font_file(&self, url: &str) -> PyResult<bool> {
    Ok(self.write_fonts()?.forget_font_file(url))
  }

  pub fn needs_compiled(
    &self,
    py: Python<'_>,
    node: PyRef<'_, CompiledNode>,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
  ) -> PyResult<(Vec<String>, Vec<usize>, Vec<String>)> {
    let settings = RenderSettings::from_py(&settings)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = node.deep;
    let node = Arc::clone(&node.node);
    let resources = self.resources.clone();
    let needs = py.detach(move || {
      run_document(deep, || {
        resources.needs((*node).clone(), stylesheet, settings)
      })
    })?;
    Ok((
      needs.images.into_iter().collect(),
      needs.faces.into_iter().collect(),
      needs.font_files.into_iter().collect(),
    ))
  }

  pub fn render_compiled(
    &self,
    py: Python<'_>,
    node: PyRef<'_, CompiledNode>,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
    encoding: Bound<'_, PyAny>,
  ) -> PyResult<Py<PyBytes>> {
    let encoding = ImageEncoding::from_py(&encoding)?;
    let settings = RenderSettings::from_py(&settings)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = node.deep;
    let node = Arc::clone(&node.node);
    let resources = self.resources.clone();

    let output = py.detach(move || {
      run_document(deep, || {
        resources.render((*node).clone(), stylesheet, settings, encoding)
      })
    })?;
    Ok(PyBytes::new(py, &output).unbind())
  }

  pub fn measure_compiled(
    &self,
    py: Python<'_>,
    node: PyRef<'_, CompiledNode>,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
  ) -> PyResult<Py<PyAny>> {
    let settings = RenderSettings::from_py(&settings)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = node.deep;
    let node = Arc::clone(&node.node);
    let resources = self.resources.clone();

    let measured = py.detach(move || {
      run_document(deep, || {
        resources.measure((*node).clone(), stylesheet, settings)
      })
    })?;
    let result = measured_node_to_py(py, &measured);
    drop_measured_node(measured);
    result
  }

  pub fn rasterize_compiled(
    &self,
    py: Python<'_>,
    node: PyRef<'_, CompiledNode>,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
  ) -> PyResult<RasterImage> {
    let settings = RenderSettings::from_py(&settings)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = node.deep;
    let node = Arc::clone(&node.node);
    let resources = self.resources.clone();
    py.detach(move || {
      run_document(deep, || {
        resources.rasterize((*node).clone(), stylesheet, settings)
      })
    })
    .map(RasterImage::new)
  }

  pub fn render_svg_compiled(
    &self,
    py: Python<'_>,
    node: PyRef<'_, CompiledNode>,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
  ) -> PyResult<String> {
    let settings = RenderSettings::from_py(&settings)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = node.deep;
    let node = Arc::clone(&node.node);
    let resources = self.resources.clone();

    py.detach(move || {
      run_document(deep, || {
        resources.render_svg((*node).clone(), stylesheet, settings)
      })
    })
  }

  pub fn render_sequence_at_time_compiled(
    &self,
    py: Python<'_>,
    scenes: Scenes<'_>,
    time_ms: i64,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
    encoding: Bound<'_, PyAny>,
  ) -> PyResult<Py<PyBytes>> {
    validate::scene_durations(scenes.iter().map(|(_, duration_ms)| *duration_ms))?;
    let time_ms = validate::non_negative("time_ms", time_ms)?;
    let encoding = ImageEncoding::from_py(&encoding)?;
    let settings = RenderSettings::from_py(&settings)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = scenes.iter().any(|(node, _)| node.deep);
    let scenes = snapshot_scenes(&scenes);
    let resources = self.resources.clone();

    let output = py.detach(move || {
      run_document(deep, || {
        resources.render_sequence_at_time(
          clone_scenes(scenes),
          stylesheet,
          settings,
          time_ms,
          encoding,
        )
      })
    })?;
    Ok(PyBytes::new(py, &output).unbind())
  }

  pub fn render_animation_compiled(
    &self,
    py: Python<'_>,
    scenes: Scenes<'_>,
    stylesheets: Vec<PyRef<'_, CompiledStyleSheet>>,
    settings: Bound<'_, PyAny>,
    fps: u32,
    encoding: Bound<'_, PyAny>,
  ) -> PyResult<Py<PyBytes>> {
    validate::scene_durations(scenes.iter().map(|(_, duration_ms)| *duration_ms))?;
    let fps = validate::fps(fps)?;
    let encoder = AnimationEncoder::from_py(&encoding)?;
    let settings = RenderSettings::from_py(&settings)?;
    let fps = encoder.validate_fps(fps)?;
    let stylesheet = stylesheets::merge(py, &stylesheets)?;
    let deep = scenes.iter().any(|(node, _)| node.deep);
    let scenes = snapshot_scenes(&scenes);
    let resources = self.resources.clone();

    let output = py.detach(move || {
      run_document(deep, || {
        resources.render_animation(clone_scenes(scenes), stylesheet, settings, fps, encoder)
      })
    })?;
    Ok(PyBytes::new(py, &output).unbind())
  }

  pub fn encode_frames(
    &self,
    py: Python<'_>,
    frames: Vec<Bound<'_, PyAny>>,
    encoding: Bound<'_, PyAny>,
  ) -> PyResult<Py<PyBytes>> {
    let encoder = AnimationEncoder::from_py(&encoding)?;
    let frames = frames
      .iter()
      .map(encode::raw_frame)
      .collect::<PyResult<Vec<_>>>()?;

    let output = py.detach(move || encoder.encode(frames))?;
    Ok(PyBytes::new(py, &output).unbind())
  }
}

impl NativeRenderer {
  /// Locked after the fonts wherever both are needed.
  fn lock_font_cache(&self) -> PyResult<MutexGuard<'_, FontCache>> {
    self
      .resources
      .font_cache
      .lock()
      .map_err(|error| RenderError::new_err(format!("renderer font cache lock poisoned: {error}")))
  }

  fn write_fonts(&self) -> PyResult<RwLockWriteGuard<'_, Fonts>> {
    self
      .resources
      .fonts
      .write()
      .map_err(|error| RenderError::new_err(format!("renderer font lock poisoned: {error}")))
  }
}

fn snapshot_scenes(scenes: &Scenes<'_>) -> Vec<(Arc<Node>, u32)> {
  scenes
    .iter()
    .map(|(node, duration_ms)| (Arc::clone(&node.node), *duration_ms))
    .collect()
}

fn clone_scenes(scenes: Vec<(Arc<Node>, u32)>) -> Vec<(Node, u32)> {
  scenes
    .into_iter()
    .map(|(node, duration)| ((*node).clone(), duration))
    .collect()
}

fn run_document<T: Send>(
  deep: bool,
  operation: impl FnOnce() -> PyResult<T> + Send,
) -> PyResult<T> {
  stack::run(deep, operation).map_err(RenderError::new_err)?
}
