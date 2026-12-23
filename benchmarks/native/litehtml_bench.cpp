#include <cairo.h>
#include <fontconfig/fontconfig.h>
#include <litehtml.h>

#include "container_cairo_pango.h"

#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

namespace {

struct png_read_cursor {
    const uint8_t* data;
    size_t size;
    size_t offset;
};

cairo_status_t read_png_from_memory(void* closure, unsigned char* out, unsigned int length) {
    auto* cursor = static_cast<png_read_cursor*>(closure);
    if (cursor->offset + length > cursor->size) {
        return CAIRO_STATUS_READ_ERROR;
    }
    std::memcpy(out, cursor->data + cursor->offset, length);
    cursor->offset += length;
    return CAIRO_STATUS_SUCCESS;
}

cairo_status_t write_png_to_vector(void* closure, const unsigned char* data, unsigned int length) {
    auto* out = static_cast<std::vector<uint8_t>*>(closure);
    out->insert(out->end(), data, data + length);
    return CAIRO_STATUS_SUCCESS;
}

class bench_container final : public container_cairo_pango {
  public:
    bench_container() = default;

    ~bench_container() override { clear_images(); }

    void set_viewport(int width, int height, double scale) {
        m_width = width;
        m_height = height;
        m_scale = scale;
    }

    void clear_images() {
        for (auto& kv : m_images) {
            if (kv.second != nullptr) {
                cairo_surface_destroy(kv.second);
            }
        }
        m_images.clear();
    }

    bool add_image_png(const char* url, const uint8_t* data, size_t len) {
        png_read_cursor cursor{data, len, 0};
        cairo_surface_t* surface =
            cairo_image_surface_create_from_png_stream(read_png_from_memory, &cursor);
        if (cairo_surface_status(surface) != CAIRO_STATUS_SUCCESS) {
            cairo_surface_destroy(surface);
            return false;
        }
        auto it = m_images.find(url);
        if (it != m_images.end() && it->second != nullptr) {
            cairo_surface_destroy(it->second);
        }
        m_images[url] = surface;
        return true;
    }

    void make_url(const char* url, const char* basepath, litehtml::string& out) override {
        if (url != nullptr) {
            out = url;
        } else if (basepath != nullptr) {
            out = basepath;
        } else {
            out.clear();
        }
    }

    cairo_surface_t* get_image(const std::string& url) override {
        auto it = m_images.find(url);
        if (it == m_images.end() || it->second == nullptr) {
            return nullptr;
        }
        return cairo_surface_reference(it->second);
    }

    double get_screen_dpi() const override { return 96.0 * m_scale; }

    int get_screen_width() const override { return m_width; }

    int get_screen_height() const override { return m_height; }

    const char* get_default_font_name() const override { return "Geist"; }

    litehtml::pixel_t get_default_font_size() const override { return 16; }

    void load_image(const char* /*src*/, const char* /*baseurl*/, bool /*redraw_on_ready*/) override {}

    void get_image_size(const char* src, const char* /*baseurl*/, litehtml::size& sz) override {
        if (src == nullptr) {
            sz.width = 0;
            sz.height = 0;
            return;
        }
        auto it = m_images.find(src);
        if (it == m_images.end() || it->second == nullptr) {
            sz.width = 0;
            sz.height = 0;
            return;
        }
        sz.width = static_cast<litehtml::pixel_t>(cairo_image_surface_get_width(it->second));
        sz.height = static_cast<litehtml::pixel_t>(cairo_image_surface_get_height(it->second));
    }

    void set_caption(const char* /*caption*/) override {}
    void set_base_url(const char* /*base_url*/) override {}
    void on_anchor_click(const char* /*url*/, const litehtml::element::ptr& /*el*/) override {}
    void on_mouse_event(const litehtml::element::ptr& /*el*/, litehtml::mouse_event /*event*/) override {}
    void set_cursor(const char* /*cursor*/) override {}
    void import_css(litehtml::string& /*text*/, const litehtml::string& /*url*/,
                    litehtml::string& /*baseurl*/) override {}
    void get_viewport(litehtml::position& viewport) const override {
        viewport.x = 0;
        viewport.y = 0;
        viewport.width = static_cast<litehtml::pixel_t>(m_width);
        viewport.height = static_cast<litehtml::pixel_t>(m_height);
    }
    void get_language(litehtml::string& language, litehtml::string& culture) const override {
        language = "en";
        culture = "US";
    }

  private:
    int m_width = 800;
    int m_height = 600;
    double m_scale = 1.0;
    std::unordered_map<std::string, cairo_surface_t*> m_images;
};

}  // namespace

extern "C" {

void* lh_bench_create() {
    FcInit();
    return new bench_container();
}

void lh_bench_destroy(void* handle) {
    delete static_cast<bench_container*>(handle);
}

void lh_bench_clear_images(void* handle) {
    static_cast<bench_container*>(handle)->clear_images();
}

int lh_bench_add_image(void* handle, const char* url, const uint8_t* data, size_t len) {
    return static_cast<bench_container*>(handle)->add_image_png(url, data, len) ? 0 : -1;
}

int lh_bench_layout_only(void* handle, const char* html, int width, int height, double scale) {
    auto* container = static_cast<bench_container*>(handle);
    container->set_viewport(width, height, scale);
    auto doc = litehtml::document::createFromString(html, container);
    if (!doc) {
        return -1;
    }
    doc->render(static_cast<litehtml::pixel_t>(width));
    return static_cast<int>(doc->height());
}

int lh_bench_render_raw(void* handle, const char* html, int width, int height, double scale,
                        uint8_t* out_buf, size_t out_len) {
    const int px_w = static_cast<int>(width * scale);
    const int px_h = static_cast<int>(height * scale);
    const size_t required = static_cast<size_t>(px_w) * static_cast<size_t>(px_h) * 4;
    if (out_len < required) {
        return -2;
    }

    auto* container = static_cast<bench_container*>(handle);
    container->set_viewport(width, height, scale);
    auto doc = litehtml::document::createFromString(html, container);
    if (!doc) {
        return -1;
    }
    doc->render(static_cast<litehtml::pixel_t>(width));

    cairo_surface_t* surface = cairo_image_surface_create_for_data(
        out_buf, CAIRO_FORMAT_ARGB32, px_w, px_h, px_w * 4);
    cairo_t* cr = cairo_create(surface);
    if (scale != 1.0) {
        cairo_scale(cr, scale, scale);
    }
    litehtml::position clip(0, 0, static_cast<litehtml::pixel_t>(width),
                            static_cast<litehtml::pixel_t>(height));
    doc->draw(reinterpret_cast<litehtml::uint_ptr>(cr), 0, 0, &clip);
    cairo_surface_flush(surface);
    cairo_destroy(cr);
    cairo_surface_destroy(surface);
    return 0;
}

int lh_bench_render_png(void* handle, const char* html, int width, int height, double scale,
                        uint8_t** out_buf, size_t* out_len) {
    const int px_w = static_cast<int>(width * scale);
    const int px_h = static_cast<int>(height * scale);

    auto* container = static_cast<bench_container*>(handle);
    container->set_viewport(width, height, scale);
    auto doc = litehtml::document::createFromString(html, container);
    if (!doc) {
        return -1;
    }
    doc->render(static_cast<litehtml::pixel_t>(width));

    cairo_surface_t* surface = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, px_w, px_h);
    cairo_t* cr = cairo_create(surface);
    if (scale != 1.0) {
        cairo_scale(cr, scale, scale);
    }
    litehtml::position clip(0, 0, static_cast<litehtml::pixel_t>(width),
                            static_cast<litehtml::pixel_t>(height));
    doc->draw(reinterpret_cast<litehtml::uint_ptr>(cr), 0, 0, &clip);

    std::vector<uint8_t> encoded;
    encoded.reserve(65536);
    cairo_status_t status =
        cairo_surface_write_to_png_stream(surface, write_png_to_vector, &encoded);
    cairo_destroy(cr);
    cairo_surface_destroy(surface);
    if (status != CAIRO_STATUS_SUCCESS) {
        return -3;
    }

    auto* copy = static_cast<uint8_t*>(std::malloc(encoded.size()));
    if (copy == nullptr) {
        return -4;
    }
    std::memcpy(copy, encoded.data(), encoded.size());
    *out_buf = copy;
    *out_len = encoded.size();
    return 0;
}

void lh_bench_free(uint8_t* ptr) {
    std::free(ptr);
}

}  // extern "C"
