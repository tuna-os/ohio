// Lets add-ons start their host programs through xdg-native-messaging-proxy,
// as common does for Firefox. Flatpak Zen cannot start them otherwise.
pref("widget.use-xdg-desktop-portal.native-messaging-proxy", 2);
