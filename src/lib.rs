//! Native extension for takumi-py. `renderer` holds the Python-facing entry point;
//! the other modules read its inputs and run Takumi's render pipeline.

mod css_source;
mod encode;
mod errors;
mod fonts;
mod images;
mod measure;
mod nodes;
mod options;
mod pipeline;
mod pyvalue;
mod raster;
mod renderer;
mod settings;
mod stack;
mod stylesheets;
mod validate;

use pyo3::{prelude::*, types::PyModule};

#[pyfunction]
fn set_glyph_cache_max_bytes(max_bytes: usize) {
  takumi_bindings_common::renderer::set_default_glyph_mode(max_bytes as f64);
}

#[pymodule]
fn _core(py: Python<'_>, module: &Bound<'_, PyModule>) -> PyResult<()> {
  module.add_class::<renderer::NativeRenderer>()?;
  module.add_class::<raster::RasterImage>()?;
  module.add_class::<images::CompiledResources>()?;
  module.add_function(wrap_pyfunction!(images::compile_resources, module)?)?;
  module.add_class::<nodes::CompiledNode>()?;
  module.add_class::<stylesheets::CompiledStyleSheet>()?;
  module.add_function(wrap_pyfunction!(nodes::compile_node, module)?)?;
  module.add_function(wrap_pyfunction!(nodes::compile_html, module)?)?;
  module.add_function(wrap_pyfunction!(nodes::parse_html, module)?)?;
  module.add_function(wrap_pyfunction!(stylesheets::compile_stylesheet, module)?)?;
  module.add_function(wrap_pyfunction!(stylesheets::compile_keyframes, module)?)?;
  module.add_function(wrap_pyfunction!(stylesheets::merge_stylesheets, module)?)?;
  module.add_function(wrap_pyfunction!(set_glyph_cache_max_bytes, module)?)?;

  module.add("TakumiError", py.get_type::<errors::TakumiError>())?;
  module.add("HtmlParseError", py.get_type::<errors::HtmlParseError>())?;
  module.add(
    "NodeValidationError",
    py.get_type::<errors::NodeValidationError>(),
  )?;
  module.add("NodeDecodeError", py.get_type::<errors::NodeDecodeError>())?;
  module.add("StyleSheetError", py.get_type::<errors::StyleSheetError>())?;
  module.add("RenderError", py.get_type::<errors::RenderError>())?;
  module.add("ResourceError", py.get_type::<errors::ResourceError>())?;
  module.add("FontError", py.get_type::<errors::FontError>())?;
  module.add("AnimationError", py.get_type::<errors::AnimationError>())?;
  module.add(
    "UnsupportedFormatError",
    py.get_type::<errors::UnsupportedFormatError>(),
  )?;

  Ok(())
}
