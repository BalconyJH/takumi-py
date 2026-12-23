//! Family-based font retention for the Python renderer.
//! Adapted from Takumi's takumi-bindings-common/src/font_cache.rs at 7ddc5c2b.
//! Copyright (c) 2025 Kane Wang, MIT license (see takumilib/LICENSE-MIT).

use std::collections::HashMap;

use takumi::prelude::{Fonts, RegisteredFamily};
use takumi_bindings_common::input::RegisteredFont;

/// Match Takumi's per-character family name folding.
fn fold(name: &str) -> String {
  name.chars().flat_map(char::to_lowercase).collect()
}

#[derive(Default)]
struct CachedFamily {
  bytes: u64,
  pinned: bool,
  last_used: u64,
  keys: Vec<String>,
}

pub(crate) struct FontCache {
  max_bytes: Option<u64>,
  by_key: HashMap<String, Vec<RegisteredFamily>>,
  families: HashMap<String, CachedFamily>,
  clock: u64,
}

impl FontCache {
  pub(crate) fn new(max_bytes: Option<u64>) -> Self {
    Self {
      max_bytes,
      by_key: HashMap::new(),
      families: HashMap::new(),
      clock: 0,
    }
  }

  pub(crate) fn lookup(&mut self, key: &str, pin: bool) -> Option<Vec<RegisteredFamily>> {
    let registered = self.by_key.get(key)?;
    self.clock += 1;
    for family in registered {
      let cached = self.families.get_mut(&fold(&family.name))?;
      cached.last_used = self.clock;
      cached.pinned |= pin;
    }
    Some(registered.clone())
  }

  pub(crate) fn touch(&mut self, families: &[String]) {
    self.clock += 1;
    for name in families {
      if let Some(cached) = self.families.get_mut(&fold(name)) {
        cached.last_used = self.clock;
      }
    }
  }

  pub(super) fn admit(
    &mut self,
    fonts: &mut Fonts,
    key: Option<&str>,
    registered: &RegisteredFont,
    pinned: bool,
  ) {
    if let Some(key) = key {
      self.remove_key(key);
      self
        .by_key
        .insert(key.to_owned(), registered.families.clone());
    }

    self.clock += 1;
    for family in &registered.families {
      let cached = self.families.entry(fold(&family.name)).or_default();
      // Charge each family independently, even when aliases share decoded bytes.
      cached.bytes += registered.bytes;
      cached.pinned |= pinned;
      cached.last_used = self.clock;
      cached.keys.extend(key.map(str::to_owned));
    }

    if !pinned && let Some(limit) = self.max_bytes {
      self.evict(fonts, limit);
    }
  }

  fn evict(&mut self, fonts: &mut Fonts, limit: u64) {
    // Keep this admission even when it alone exceeds the budget.
    let now = self.clock;
    let eligible = |family: &CachedFamily| !family.pinned && family.last_used != now;
    while self.unpinned_bytes() > limit {
      let Some((oldest, cached)) = self
        .families
        .iter()
        .filter(|(_, family)| eligible(family))
        .min_by_key(|(_, family)| family.last_used)
      else {
        break;
      };

      // Release the other families from the same font collections as well.
      let mut release = vec![oldest.clone()];
      for key in &cached.keys {
        for family in &self.by_key[key] {
          let name = fold(&family.name);
          if !release.contains(&name) {
            release.push(name);
          }
        }
      }

      for name in release {
        if self.families.get(&name).is_some_and(eligible) {
          // The bundled Geist is a system font, separate from registered faces.
          fonts.unregister_family(&name);
          self.forget(&name);
        }
      }
    }
  }

  fn unpinned_bytes(&self) -> u64 {
    self
      .families
      .values()
      .filter(|family| !family.pinned)
      .map(|family| family.bytes)
      .sum()
  }

  fn remove_key(&mut self, key: &str) {
    for family in self.by_key.remove(key).into_iter().flatten() {
      if let Some(cached) = self.families.get_mut(&fold(&family.name)) {
        cached.keys.retain(|each| each != key);
      }
    }
  }

  pub(crate) fn forget(&mut self, family: &str) {
    if let Some(cached) = self.families.remove(&fold(family)) {
      for key in cached.keys {
        self.remove_key(&key);
      }
    }
  }

  pub(crate) fn clear(&mut self) {
    *self = Self::new(self.max_bytes);
  }
}
