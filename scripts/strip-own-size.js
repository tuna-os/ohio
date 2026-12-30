// A strip client that draws its own size after its first configure, as
// Ghostty does with window-width/window-height (tuna-desktop#3698).
// Run by system-proof.sh with WAYLAND_DEBUG=1; strip_own_size.py reads it.
imports.gi.versions.Gtk = '4.0';
const {Gtk, GLib} = imports.gi;

Gtk.init();
const loop = new GLib.MainLoop(null, false);
const window = new Gtk.Window();
let resized = false;
window.connect('realize', () => window.get_surface().connect('layout', () => {
    if (resized)
        return;
    resized = true;
    window.set_default_size(1340, 784);
}));
window.present();
GLib.timeout_add(GLib.PRIORITY_DEFAULT, 4000, () => {
    loop.quit();
    return GLib.SOURCE_REMOVE;
});
loop.run();
