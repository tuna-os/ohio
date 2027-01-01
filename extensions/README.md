# Ohio's Tuna extensions

Ohio's [Tuna extensions](https://github.com/tuna-os/tuna-desktop/blob/main/docs/extensions.md):
programs that give Tuna Desktop what Bluefin Dakota's GNOME Shell extensions
give GNOME. One, Passwords, is new. They are Ohio's choice of features, so they live here and not in
Tuna Desktop, which has only the extension system and its own extensions.

| Extension | Replaces (GNOME uuid) | In Ohio |
|---|---|---|
| [Valent](#valent) | `gsconnect@andyholmes.github.io`, `valent@andyholmes.ca` | on |
| [Custom Command Menu](#custom-command-menu) | `custom-command-list@storageb.github.com` | on |
| [BudsLink](#budslink) | `BudsLink-Companion@maniacx.github.com` | on |
| [Tailscale](#tailscale) | `tailscale-gnome-qs@tailscale-qs.github.io` | on |
| [Sync Folder](#sync-folder) | `syncthing-toggle@projectbluefin.io` | off |
| [Power Status](#power-status) | `power-status-color@projectbluefin.io` | off |
| [Passwords](#passwords) | none | on |

Dakota's other extensions are features built into Tuna's shell
([extension ports](https://github.com/tuna-os/tuna-desktop/blob/main/docs/extension-ports.md)).
`files/tuna-extensions/zz3-tuna-extensions.gschema.override` turns both kinds
on. An extension's id, `org.tuna.extensions.<Name>`, and its settings stay the
same as when Tuna Desktop shipped it, so nothing a person set is lost.

## Layout

- `src/<name>.rs`, `src/bin/`: one program per extension, `tuna-ext-<name>`.
- `share/tuna/extensions/`: manifests, the settings schemas they read, icons
  and listing pictures. Upstream schemas keep their id and dconf path, so
  Dakota's defaults (`files/dconf/08-dakota-extension-defaults`) apply.
- `share/nautilus-python/extensions/`: the Tailscale extension's Files menus.
- `elements/tuna/ohio-extensions.bst` builds and installs all of it.

None of them loads the upstream JavaScript. A file that follows upstream logic
closely says so and names its licence.

## Working on them

```sh
cd extensions
cargo test --locked
cargo clippy --locked --all-targets -- -D warnings
python3 tests/test_nautilus_tailscale.py
```

They link `tuna-extension`, tuna-desktop's SDK, at the revision in
`Cargo.toml`. After any change to `Cargo.lock`, refresh the element's crates
with `just bst source track tuna/ohio-extensions.bst`;
`scripts/test_ohio_extensions.py` fails while they differ.

tuna-desktop's CI also builds them, from the commit in its
`scripts/tuna-ohio-extensions`, to test its shell against them. To see one in a
nested session, run `scripts/tuna-gtk-shell-proof --extensions-only` there.

## Passwords

Bitwarden's and 1Password's logins in the overview's search
(`extensions/src/passwords.rs`). People see and change their passwords in
each manager's own app; the extension finds and copies them.

| Typed | Copies |
|---|---|
| `pw github` | the password |
| `pw github user` | the user name |
| `pw github code` | the one-time code |
| `pw lock` | nothing: it locks an open vault |
| `pw bitwarden` | nothing: it opens the app, where it is installed |

A login needs every word in its name, user name or web address; at most five
rows show. A closed vault has one row, **Unlock Bitwarden** or **Unlock
1Password**. Once it is open, the notification has buttons for what had been
searched for.

It shows nothing unless the manager's own command-line program is installed:

- **Bitwarden**: `bw`, from `PATH`, Homebrew (`brew install bitwarden-cli`) or
  the app's Flatpak, `com.bitwarden.desktop`. Signing in is done once, by
  `bw login` in a terminal, which the **Sign In** row opens. A self-hosted
  server needs `bw config server` first.
- **1Password**: `op`, beside the desktop app, with **Integrate with 1Password
  CLI** on in the app's Developer settings. 1Password's Flatpak and Snap can't
  do that
  ([1Password](https://www.1password.dev/cli/app-integration)). 1Password asks
  for the fingerprint or password itself.

What it does with secrets:

- It asks for Bitwarden's master password with the shell's own dialog, the
  keyring's, and hands it to `bw` in the environment, not in the arguments,
  which other users could read. It keeps the session key that `bw` answers, in
  memory. `bw serve` isn't used: any program could ask it for passwords.
- Names, user names and web addresses stay in memory while a vault is open. A
  password is fetched when its row is chosen.
- It goes to the clipboard by the shell's `copy-secret`: marked as a secret,
  out of the clipboard history, gone after 30 seconds.
- A Bitwarden login with master password re-prompt asks again each time.
- The vaults lock with the screen, before sleep, and after ten minutes without
  use (a setting). 1Password also locks by its own settings: for it, locking
  here means forgetting the names.
- `bw` has one session at a time. Unlocking here ends one that a terminal
  has, and the other way around.

It runs without a `[sandbox]`, as it starts other programs, and lifts its
address-space limit, as `bw` reserves over 10 GiB. It needs a Tuna Desktop
with `copy-secret`, and finds nothing on an older one. Filling in forms is the
managers' browser add-ons' work.

`extensions/tests/fixtures/passwords/` has the stand-ins for `bw` and `op`
that the tests run. The one for `op` follows its documentation and has not been
compared with the real program.

## Tailscale

A Quick Settings toggle titled Tailscale, over the LocalAPI
(`/run/tailscale/tailscaled.sock`, `GET /localapi/v0/status`,
`/localapi/v0/prefs`, `PATCH /localapi/v0/prefs` with `…Set` keys).
It does not poll on a short timer as Ohio's patch does: it streams
`GET /localapi/v0/watch-ipn-bus` and reads the daemon again when a
notification arrives (bursts make one read, at most one a second, or one
every 5 s for changes to peers alone), after an action, and every 60 s as a
safety net. It subscribes with `mask=4112` (no private keys, peer changes),
which tailscaled 1.104 and later accept; a refusal is logged once. While the daemon is absent or
the stream fails it reconnects after 1 s, doubling to 60 s. The menu has:

- **Exit Node**: None, the current node, the daemon's suggestion and the
  tailnet's own exit nodes.
- **Mullvad**: a submenu of countries, each a submenu of cities, as
  Tailscale's own apps list them. A city is one row (its current server,
  else its highest-priority online one), so hundreds of servers fit.
- **Devices** (upstream's "Nodes"): online devices first, each with its address;
  choosing one copies it (`set-clipboard`). Upstream copies on a long
  press.
- The Accept Routes / Accept DNS / Allow LAN Access / Shields Up / SSH
  Server switches.
- **Profiles**: the login profiles, switched with
  `POST /localapi/v0/profiles/<id>`.
- The tailnet file rows, and "Set up Tailscale…".

Setup launches
`org.projectbluefin.dakota.TailscaleSetup.desktop` when the operator is
not the user or the backend needs login, as Ohio's patch does.
In the top bar it shows the extension's `TailscaleIndicator` as
Quick Settings system indicators (`set-indicator` with `area`
`quick-settings`, among the system status icons where GNOME's
`addExternalIndicator` puts them):

| State | Top bar |
|---|---|
| Running (`WantRunning` and `BackendState` `Running`, Ohio's patch) | the Tailscale logo |
| Running through an exit node (`ExitNodeID` set) | the logo, then `network-vpn-symbolic` |
| Off, starting, needing login or approval, daemon unreachable or absent | nothing |

The logo is upstream's `icons/tailscale-symbolic.svg` (GPL-3.0),
installed unmodified as
`extensions/share/tuna/extensions/icons/hicolor/scalable/status/tailscale-symbolic.svg`
(provenance in `extensions/share/tuna/extensions/icons/README`; tuna-desktop docs/extensions.md,
"Icons"). Running under another operator still shows the logo, as
upstream's `running` doesn't depend on the operator.
Capabilities: `add-indicator`, `add-quick-settings-toggle`,
`add-search-provider`, `send-notification`, `set-clipboard` and
`supersede-tray-items`. The manifest supersedes
`tailscale systray`'s StatusNotifier item (`Id` `tailscale`, process
`tailscale`). Hiding it needs no change to the systray process, and the
icon returns when the extension is off or crashes.

### Device search

Typing `ts` and part of a device's name in the overview lists the tailnet's
online devices that match (`extensions/src/tailscale/search.rs`,
tuna-desktop#1911). Every word must be in the MagicDNS name or the device's own name; at
most five are listed. Choosing one asks the file manager
(`org.freedesktop.FileManager1.ShowFolders`) to open `sftp://<address>/`, so
the device must run an SSH server that allows SFTP and the file manager asks
for the sign-in. If it can't connect, the file manager says why.

Not listed: offline devices, Mullvad's servers, and phones and TVs, which
serve no SFTP. Nothing is listed while Tailscale is off.

`add-search-provider` is a sensitive permission: the extension sees what is
typed after `ts `, and nothing of any other search
([security model](https://github.com/tuna-os/tuna-desktop/blob/main/docs/security-model.md#extension-search)). It matches the words
against the devices it already knows and sends them nowhere. Taking the
permission back in Extensions leaves the rest of the extension working.

### Tailnet files

While Tailscale runs and the user is its operator, the extension also
brings the tailnet's files to the desktop
(`extensions/src/tailscale/files.rs`, tuna-desktop#1906):

- **Tailnet in Nautilus (Taildrive).** tailscaled serves every folder
  shared on the tailnet over WebDAV at
  `http://100.100.100.100:8080/<tailnet>/<machine>/<share>`; Nautilus
  opens it through gvfs. With the node attribute `drive:access`, the
  extension keeps a `dav://100.100.100.100:8080/<CurrentTailnet.Name>/ Tailnet`
  line in Nautilus's bookmarks (`$XDG_CONFIG_HOME/gtk-3.0/bookmarks`),
  and the menu gains **Open Tailnet Files**, which asks the file manager
  over `org.freedesktop.FileManager1.ShowFolders` (an extension has no
  display). The line goes when Tailscale stops, the daemon goes, or the
  extension stops; a stale one is removed on the next start. Other lines
  are never touched, and the file is replaced atomically.
  Nautilus's Network view finds machines over mDNS, which does not cross
  Tailscale; this bookmark is the tailnet's equivalent.
  tailscaled alone decides which machines the folder lists, so a listed
  machine may show nothing or
  [fail to open](https://github.com/tuna-os/tuna-desktop/blob/main/docs/troubleshooting.md#tailnet-files).
- **Share Public Folder.** With `drive:share`, a check row shares the
  user's Public folder (`XDG_PUBLICSHARE_DIR`, GNOME's File Sharing
  folder) as the Taildrive share `public` (`PUT` / `DELETE
  /localapi/v0/drive/shares`). A `public` share that points elsewhere is
  the user's own: the row shows greyed and leaves it alone. Other folders
  are shared from Nautilus (tuna-desktop#1910): an extension has no folder chooser.

Files rows come out of the menu's exit-node budget (32 rows in all).

Implemented as `tuna-ext-tailscale` (`extensions/src/tailscale.rs`).
On in Ohio, though off in Dakota (tuna-os/ohio#235). Without tailscaled (no socket) it shows nothing, adds no
bookmark and receives nothing, and notices a daemon that starts within
60 s.
Proofs `G-TAILSCALE-INDICATOR`, `G-TAILSCALE-FILES` and
`G-TAILSCALE-DROP` (tuna-desktop `scripts/tuna-gtk-shell-proof`) run it in a nested
session against a stand-in LocalAPI (tuna-desktop `scripts/lib/tuna-tailscale-mock.py`):
the top-bar icons, the Tailnet bookmark, and a received Taildrop file.

**Taildrop.** Files sent to this machine wait in tailscaled's inbox until
someone runs `tailscale file get`; macOS, Windows and mobile save them to
Downloads on their own, and the extension does the same
(`extensions/src/taildrop.rs`). A worker thread reads
`GET /localapi/v0/files/` when the IPN bus reports a change and every
60 s, apart from the main loop, so a long
transfer never delays the shell's heartbeat. Each waiting file streams
(`GET /localapi/v0/files/<name>`, with no size cap and a per-read
timeout; it does not go through `http::unix`'s 4 MiB cap) to a hidden
`.<name>.part` in the XDG download directory, is linked to a free name
(`name (1).ext`, never replacing a file), and only then `DELETE`d from
the inbox. A transfer that ends early leaves no file and stays in the
inbox for the next check. A name that is not one plain path component
(`/`, `\`, control characters, `.`, `..`, over 239 bytes) is refused
and left in the inbox. One notification per check's batch: "Received
<name>", or "Received N files", with "Saved to Downloads" and a **Show
in Files** button (a notification action, API 1's `notify` `id` and
`actions`), which shows that batch selected in the file manager
(`org.freedesktop.FileManager1.ShowItems`); a new batch's notice replaces
the last one's. tailscaled
accepts Taildrop only from the user's own devices. The directory is
`$TUNA_TAILSCALE_DOWNLOADS` when set (tests), else the XDG download
directory, else `~/Downloads`. Proof `G-TAILSCALE-DROP` leaves a file in
the stand-in's inbox and checks it lands in Downloads under a free name,
leaves the inbox, and posts a notification with the Show in Files
button.

### Nautilus: Send to Tailscale Device, Share on Tailnet

A nautilus-python plugin ships next to the extension
(`extensions/share/nautilus-python/extensions/tuna-tailscale.py`, installed as
`/usr/share/nautilus-python/extensions/tuna-tailscale.py`). It uses the same LocalAPI socket, with Python's standard
library and PyGObject only:

| Selection | Menu | LocalAPI |
|---|---|---|
| Regular local files | **Send to Tailscale Device** ▸ one row per target, sorted by name | `GET /localapi/v0/file-targets`, leaving out nodes whose `Online` is false; each file is sent with `PUT /localapi/v0/file-put/<StableID>/<escaped name>`, streamed with its `Content-Length`, in a background thread |
| One local folder, not shared | **Share on Tailnet** | `PUT /localapi/v0/drive/shares` with `{"name", "path"}` |
| One local folder, shared | **Stop Sharing on Tailnet** | `DELETE /localapi/v0/drive/shares`, with the share's name as the raw body (tailscaled does not read it as JSON) |

The share name is the folder's name in lowercase, with each character
that tailscaled's `drive.NormalizeShareName` refuses replaced by `_`. A
`_2`, `_3`… suffix keeps it from replacing another folder's share. A
notification through `org.freedesktop.Notifications` reports each send
and share, or the error tailscaled returned.

The plugin adds no menu item unless all of these hold:

- `org.tuna.extensions.Tailscale` is in `org.tuna.shell.extensions
  enabled-extensions`. Without that schema it counts as off.
- The socket exists and `GET /localapi/v0/status` answers within 0.3 s
  with `BackendState` `Running`.
- For sending, file targets exist or the node has
  `https://tailscale.com/cap/file-sharing` in `Self.CapMap`. With the
  capability and no online target, the submenu shows "No Devices Online".
- For sharing, the node has `drive:share` in `Self.CapMap`.

tailscaled's answers are cached for 5 s, so opening a context menu
costs at most one short LocalAPI round trip. A daemon that does not
answer adds no menu items for the next 5 s. `TUNA_TAILSCALE_SOCKET`
overrides the socket path.

Tests: `extensions/tests/test_nautilus_tailscale.py` runs the
plugin against a fake LocalAPI (`extensions/tests/tuna_localapi_fake.py`).
It covers targets, the file-put and drive/shares requests, and each
gate. With PyGObject and Nautilus's typelib present, it also checks the
`enabled-extensions` read and the `Nautilus.MenuItem` tree.

## Valent

The owner chose [Valent](https://github.com/andyholmes/valent) over
GSConnect. Valent is Andy Holmes's GTK 4 KDE Connect implementation, the
successor to GSConnect. `tuna-ext-valent`
(`extensions/src/valent.rs`) is a Quick Settings tile modelled
on GSConnect's, talking only to the public D-Bus surface that Valent's own
GNOME Shell extension (`valent@andyholmes.ca`) uses:

- **The application.** Tuna's build, `org.tunaos.valent` at
  `/org/tunaos/valent`, or upstream's, `ca.andyholmes.Valent` at
  `/ca/andyholmes/Valent`. The tile drives whichever runs, Tuna's first;
  with neither running, the first installed. Both serve the same API.
  `org.freedesktop.Application` `Activate` starts it, and
  `ActivateAction` runs `quit`, `window` (`"main"` or a device id),
  `share-dialog` or `messages-window`.
- **The device model.** An ObjectManager there exports each device at
  `…/Device/<id>`:
  - `ca.andyholmes.Valent.Device` gives `IconName`, `Id`, `Name` and
    `State` (1 connected, 2 paired).
  - The device's `org.gtk.Actions`: `battery.state` (an `a{sv}` with
    `charging`, `percentage` and `is-present`), `findmyphone.ring`,
    `clipboard.push`, `sftp.browse`, `ping.ping` and `sms.sync`.

It re-reads on Valent's signals, its name coming and going, and its desktop
file or icon appearing or disappearing in the data directories (file
monitors, also for directories that do not exist yet). That is how an install
or removal shows at once on any bus. The bus's `ActivatableServicesChanged`
is also followed where the bus sends it (dbus-daemon does, dbus-broker does
not). It also checks every 5 minutes, for anything neither reports.

The tile:

- **Title and subtitle.** It reads "Valent". Underneath it shows the
  connected device's name, "N Connected", "Disconnected" or "Off".
  Clicking it starts or stops Valent.
- **Menu ("Devices").** One row per paired device, connected first, with
  its icon and name. On the right is its battery icon and level, with
  "(charging)", or "Disconnected". Choosing a device opens its page in
  Valent.
- **Per-device actions.** Under each connected device: Ring, Send Files…,
  Share Clipboard, Messages, Browse Files and Ping. Each is offered only
  while the device enables it.
- **Device indicators.** GSConnect's `show-indicators`, off by default:
  a top-bar button for each connected device (at most five), with its
  battery and actions. The switch is in the Extensions window
  (`org.tuna.extensions.valent`; `add-panel-menu`). GSConnect's keyboard
  shortcuts for device actions are not ported.
- **Footer.** Pair New Device… opens Valent's main window. Valent
  Settings uses `app.preferences`. The tuna-os fork adds that action;
  with stock Valent, which lacks it, the main window opens instead.
- **Live updates.** Battery, connection and new devices update without
  reopening, from Valent's D-Bus signals.

On by default: Ohio enables it in place of Dakota's default
GSConnect, and preinstalls Tuna's Valent build from FlatPark.

**Tuna's Valent build.** tuna-os/valent carries the changes in
[Valent parity](https://github.com/tuna-os/tuna-desktop/blob/main/docs/valent-parity.md) under its own app id,
`org.tunaos.valent`, as tuna-os/blueshell does, because
`ca.andyholmes.Valent` is upstream's own nightly Flatpak (Valent is not
on Flathub). Its releases attach
the built Flatpak tree, which FlatPark (`registry/org.tunaos.valent`)
installs as extra-data. Flatpak keys app data on the id, so someone
moving from upstream's nightly Valent re-pairs, or copies
`~/.var/app/ca.andyholmes.Valent/config/valent` and `…/data/valent` to
the same places under `~/.var/app/org.tunaos.valent/` before its first
start. A user who had GSConnect or Valent's
extension enabled under GNOME gets it through `gnome-uuid`.

**Migrating from GSConnect.** Paired devices do not carry over: GSConnect
and Valent keep their own certificates and pairing data, and Valent has
no importer. Re-pair once:

1. Open Valent (Quick Settings → Valent → Pair New Device…).
2. On the phone, open KDE Connect, choose the computer, and tap Pair.
3. Accept the request in Valent.

The phone keeps its KDE Connect settings. GSConnect's old pairing data
under `~/.config/gsconnect` can be removed afterwards.

The extension runs sandboxed, with only its dconf settings and Valent's bus
names granted ([extensions](https://github.com/tuna-os/tuna-desktop/blob/main/docs/extensions.md#sandbox)).

Proof `G-VALENT-QS` drives the tile against a stand-in Valent
(tuna-desktop `scripts/lib/tuna-valent-mock.py`). Two devices are paired: one connected
at 64% and charging, one disconnected. The proof checks:

- the tile's subtitle;
- every menu row;
- that every action reaches Valent's D-Bus API;
- that the tile stops the service.

It saves screenshots of the tile and of its open menu.

Feature parity with GSConnect, and the gaps Tuna fills, are in
[Valent parity](https://github.com/tuna-os/tuna-desktop/blob/main/docs/valent-parity.md).

## Custom Command Menu

Done: `tuna-ext-command-menu`, manifest
`extensions/share/tuna/extensions/org.tuna.extensions.CommandMenu.toml`, logic in
`extensions/src/command_menu.rs`. The upstream v16 schema
ships in `extensions/share/tuna/extensions/schemas/`, so Dakota's
`04-bluefin-custom-command-menu` defaults and users' own entries apply
unchanged. The extension watches the settings and rebuilds the menu when
they change; it does not poll.

The menu is built from `command1`…`command99` in `command-order`, with
the extension's label grammar:

- `---Text` / `~~~Text`: a separator plus a section label.
- `---` / `~~~` / `───`: a separator. Leading, trailing and doubled
  separators are dropped, as GNOME's menus hide them.
- `*Item`: an item in the submenu named by the row above it.
- `$(cmd)`: substituted once with a 2 s timeout.
- `##showapplications`: the shell shows the app grid.
- Any other command runs as `bash -c <command>`.

The menu goes where the upstream extension's `enable()` adds it with
`Main.panel.addToStatusArea`, from `menulocation-setting` and
`menuposition-setting` (a `set-panel-menu` placement):

- 0 (the default): the left box right after Activities; the position is
  ignored.
- 1: the left box at the position. projectbluefin/common's
  `04-bluefin-custom-command-menu` sets 1 and 0, so Bluefin's logo menu
  is first in the bar, ahead of Activities, on Dakota and on Ohio.
- 2: the right box at the position, counting the bar's own items there.

Changing either key moves the menu at once. Presses on a menu
ahead of Activities are the menu's: the shell reports where it drew
Activities (control `SetActivitiesBounds`) and only that span toggles the
overview (G-PANEL-EXT-PLACEMENT).

Known gap:

- With `menuoptions-setting` 0 or 1, the button shows
  `utilities-terminal-symbolic` beside the label.

## BudsLink

`tuna-ext-budslink`, manifest `org.tuna.extensions.BudsLink`
(`add-panel-menu`), code `extensions/src/budslink.rs`.

- Reads BlueZ and the app again when one of them signals a change (a
  device connecting, `DeviceAdded`, a device's `PropertiesChanged`), not on
  a timer. It holds the BudsLink service (`io.github.maniacx.BudsLink`,
  `HoldService` renewed every 120 s) only while a connected device
  advertises a supported UUID, and releases it otherwise.
- Only `HoldService` may D-Bus-activate the app. `ReleaseService` runs
  only after a hold succeeded, so an absent Flatpak is never started.
  This follows Ohio's startup patch.
- `ServiceVersion` must be `0.0.1`.
- One top-bar menu shows, per device:
  - its alias;
  - a round gauge per battery;
  - the two toggle sets, as linked buttons;
  - the visible options box's slider, check and radio rows.
- The panel label is the battery level when `enable-battery-indicator-text`
  is set. Rows call `UiAction` on the device.
- With no device, there is no menu.
- It runs sandboxed, with only its dconf settings and the bus names of
  BlueZ and the BudsLink app granted ([extensions](https://github.com/tuna-os/tuna-desktop/blob/main/docs/extensions.md#sandbox)).
- Not ported: custom level colours, the hover popup and the system-tray
  indicator mode.
- Upstream schema shipped unchanged:
  `extensions/share/tuna/extensions/schemas/org.gnome.shell.extensions.BudsLink-Companion.gschema.xml`.

## Sync Folder

`tuna-ext-syncthing`, manifest `org.tuna.extensions.Syncthing`
(`add-quick-settings-toggle`, `send-notification`), code
`extensions/src/syncthing.rs`.

- The Sync Folder toggle starts and stops the `service-name` user unit
  with `systemctl --user`. The name is checked against upstream's rule
  first.
- The subtitle follows the unit's `LoadState`/`ActiveState` and
  `GET /rest/noauth/health` on `127.0.0.1:<port>`: Running, Stopped,
  Starting, Stopping, Error, "Invalid service name" or "Service
  unavailable".
- The REST check is Syncthing's unauthenticated health endpoint, so the
  extension never reads or sends the API key: whatever else listens on
  the configured port gets no secret (tuna-desktop#1657).
- "Sharing Settings…" opens the web UI through the desktop portal, so the
  browser does not inherit the extension's sandbox.
- It runs sandboxed ([extensions](https://github.com/tuna-os/tuna-desktop/blob/main/docs/extensions.md#sandbox)); a `port` other
  than 8384 must also be allowed in the manifest's `net-connect`.
- A failed start or stop posts "Unable to Change File Sharing".
- Polls every 60 s, and every 2 s while a change settles.
- Upstream's sharing controls, metered-network pause and
  start-on-login belong to its Quadlet mode.
- Only `start-stop-only` (Dakota's default) is ported. Quadlet
  provisioning, folder setup and the metered-network pause
  (`resume-when-unmetered`) are not.
- Off by default, as in Dakota. Ohio ships the native
  `syncthing.service` for it.

## Power Status

Done: `tuna-ext-power-status`, manifest
`extensions/share/tuna/extensions/org.tuna.extensions.PowerStatus.toml`, logic in
`extensions/src/power_status.rs`. It is written from a
description of the upstream behaviour alone, since upstream declares no
licence.

Only when a restart is due, a restart icon (`system-reboot-symbolic`)
shows in the top bar, with a menu that says why:

- **Pending** (toned `warning`, yellow, "Restart to finish updating"):
  an update waits for a restart.
- **Overdue** (toned `error`, red): the update has waited 7 days
  ("Restart recommended: update waiting N days"), or uptime has reached
  30 days ("Restart recommended: up N days", which wins).

The tone is also spoken in the accessible description. On a shell without
the `tone` feature the overdue icon is `dialog-warning-symbolic` instead.
With the `power-button` setting (off by default,
`org.tuna.extensions.power-status`) Quick Settings' power button is
coloured the same way, as upstream does, instead of the icon and its
menu. A change applies at once.

The shell detects both facts and the port only subscribes to
`restart-pending` and `uptime`
([system status](https://github.com/tuna-os/tuna-desktop/blob/main/docs/extensions.md#system-status)). An update has waited
since the `since` it is given: the marker's last write, so staging a
newer image starts the count again. `bootc` alone gives no time, so it
never becomes overdue by waiting.

The port sleeps until the shell or a setting wakes it, and every 60 s
checks whether another day has passed.

The menu's "Restart…" row has the subtitle "Update waiting N days" and
calls `org.gnome.SessionManager.Reboot`,
which shows the shell's own restart confirmation. Capabilities:
`add-panel-menu`, `decorate-shell` and `read-system-status`. Off by
default, as in Dakota.
