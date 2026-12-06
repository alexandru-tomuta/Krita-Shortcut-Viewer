# Shortcut Viewer for Krita

A docker that draws a keyboard and labels every key with what it does in **your** Krita,
for whichever modifier keys you hold or lock. It reads the shortcuts Krita actually has
configured, so custom shortcuts show up as soon as you change them.

![Shortcut Viewer with ⌘ locked and the Z key pinned](docs/screenshot.jpg)

## What it shows

- **Keyboard shortcuts**, from *Settings › Configure Krita › Keyboard Shortcuts*.
  Shortcuts that belong to one tool (the path tool's `P`, the text tool's `⌘B`) appear
  only while that tool is active, as they do in Krita.
- **Canvas inputs**, from your active profile in *Settings › Configure Krita › Canvas Input
  Settings*: `Space`-drag to pan, `R`-click to select a layer, `1`–`6` for zoom and rotation, and
  so on. Inputs that need only modifiers and the mouse or pen (`⌘`-click to sample a colour)
  are listed under **Mouse & pen**.
- **Modifier layers**: hold `⇧`, `⌃`, `⌥`, `⌘` (or any combination) and the keyboard switches
  to that layer. Click a modifier keycap to lock it instead of holding it. Click `fn` to see
  `fn`+arrow (Page Up/Down, Home, End) and `fn`+delete.
- **Details**: hover a key to list everything bound to it on every layer; click to pin it.
- **Active tool's modifiers**: the built-in modifier keys of the current tool, e.g. for the
  Transform tool `⇧` keeps the aspect ratio and `⌘` gives perspective. These are not
  configurable in Krita, so they come from a table taken from the Krita 5.3 manual.
- **Warnings**: a red outline where two actions share a key, a hatched key where macOS takes the
  shortcut before Krita sees it (`⌘Space` Spotlight, `⌘H` Hide, `⌘Tab`…), and a list of
  shortcuts on keys this keyboard doesn't have (e.g. `Insert`).

Colours follow the classic Krita 2.8 cheat sheet: `⇧` yellow, `⌘` blue, `⌥` red, `⌃` green;
combinations mix them. Canvas inputs are in italics.

## Requirements and limits

- Krita 5.x (PyQt5). Tested on Krita 5.3.5 on macOS. Krita 6 (PyQt6) is not supported yet.
- The keyboard drawn is an **Apple Magic Keyboard without numpad, ISO layout, with U.S.
  input-source legends**. On other layouts the keys are still placed by what they type in the
  U.S. layout.
- On macOS, Krita's "Ctrl" is the `⌘` key and "Meta" is the `⌃` key; the docker shows the Mac
  symbols. On Windows and Linux the Mac `command` keycap is treated as the Meta/Win key.
- The physical `fn` key can't be detected, so `fn` is click-to-lock only.
- The macOS-reserved list is the macOS defaults; if you changed them in System Settings, it
  won't know.

## Install

**From a zip** (easiest): download `shortcut_viewer.zip` from the
[latest release](https://github.com/alexandru-tomuta/Krita-Shortcut-Viewer/releases/latest), then in
Krita, *Tools › Scripts › Import Python Plugin from File…*, pick the zip, and restart Krita.

**By hand**: in Krita, *Settings › Manage Resources › Open Resource Folder*, and copy
`shortcut_viewer.desktop` and the `shortcut_viewer` folder into its `pykrita` folder. On macOS
that is `~/Library/Application Support/krita/pykrita/`.

Then:

1. *Settings › Configure Krita › Python Plugin Manager*, tick **Shortcut Viewer**, restart Krita.
2. Open a document and turn on *Settings › Dockers › Shortcut Viewer*.

The keyboard scales to the docker's width. When the docker is narrow, keys show the action's
icon (or a dot) instead of its name; hover for the names, or float the docker and make it wider.

## Development

Make the zip for *Import Python Plugin from File…*:

```bash
zip -r shortcut_viewer.zip shortcut_viewer.desktop shortcut_viewer -x '*__pycache__*'
```

Run the tests (needs Python 3 with PyQt5, e.g. `pip install PyQt5`):

```bash
python3 -m unittest discover -s tests
```

Layout of the code:

- `shortcut_viewer/layout.py`: the keyboard's geometry, legends and modifier mapping.
- `shortcut_viewer/bindings.py`: reads Krita's actions and canvas input profile; the
  macOS-reserved and tool-modifier tables.
- `shortcut_viewer/keyboard.py`: draws the keyboard and handles hover and clicks.
- `shortcut_viewer/docker.py`: the docker, polling of modifier keys and the active tool.

## License

MIT, see [LICENSE](LICENSE).
