# Baryta

<img src="media/icons/icon.svg" width="96" height="96" alt="Baryta logo">

Baryta converts scans of film negatives and slides into finished pictures. It is a fork of [NegPy](https://github.com/marcinz606/NegPy) by [marcinz606](https://github.com/marcinz606) and the NegPy contributors. Baryta keeps NegPy's engine and gives it a simpler interface for people who scan their own film with a film scanner or a camera.

The aim is the same quality with fewer steps. Every conversion, every control and every export of NegPy is in Baryta, and a picture edited with the same settings gives the same pixels.

Baryta is in early development. It has no release builds yet, so you run it from source (see **Run Baryta** below).

## What Baryta changes

Baryta changes only the interface. The image pipeline, the file formats and the scanner support are NegPy's.

* **One column**: the controls are in one column on the right, in the order you use them on a roll: setup, convert, roll settings, then each frame. The group tabs are gone.
* **Plain names**: the controls have everyday names, for example Brightness for Print Density.
* **A new roll opens converted**: an imported roll opens on the Light Table with every frame converted. The first frame you open shows the Test Strip, so you start by picking a version by eye.
* **Test strips first**: the Tone, Color and Print Look cards start with a button for their test strip (Test Strip, Ring-around, Paper Test Strip).
* **Crop in the top bar**: Crop opens the crop and straighten tools in place of the column, and Done closes them.
* **Night and Day**: a dark Night appearance and a cream Day appearance, chosen in Preferences. The sliders have a thick track, a large knob and a mark at the default value.
* **Spacing**: more space around the controls, and the buttons in a card header show only when the pointer is on the header.
* **Card layout**: Preferences can merge related cards into fewer, larger cards (Combined layout).

Each new NegPy release merges into Baryta automatically when the tests pass ([NegPy Sync](.github/workflows/upstream-sync.yml)). A merge that needs a person opens an issue. NegPy's files keep their text, so the merges stay clean: the name Baryta and the plain control names replace NegPy's at display time.

## Run Baryta

You need [uv](https://docs.astral.sh/uv/) and [rustup](https://rustup.rs/). The full steps for each operating system are in [CONTRIBUTING.md](CONTRIBUTING.md#development-setup).

```bash
git clone https://github.com/f-loren/baryta.git
cd baryta
make install   # install the dependencies and build the Rust core
make run       # start Baryta
```

Baryta keeps its data in `Documents/Baryta`. It does not share edits or settings with an installed NegPy. The `NEGPY_USER_DIR` environment variable sets a different folder.

## Report a problem

Report problems with Baryta in the [Baryta issues](https://github.com/f-loren/baryta/issues), not in NegPy's tracker. If the same problem occurs in NegPy, report it to NegPy as well.

## Credits and license

Baryta is a modified version of NegPy. The changes start in November 2026 and are in the history of this repository.

* NegPy, its engine, its documentation and its translations are the work of marcinz606 and the [NegPy contributors](https://github.com/marcinz606/NegPy/graphs/contributors).
* Baryta and NegPy are free software under the [GNU General Public License version 3](LICENSE). You can share and change them under the terms of that license. They come with no warranty.
* The complete source of Baryta is in this repository. A Baryta release will contain the source of that release.
* Third-party code and data and their licenses are listed in [NOTICE.md](NOTICE.md).
* The About dialog in the app credits NegPy and the GPL.

If Baryta is useful to you, support the author of NegPy: [buy marcinz606 a roll of film](https://ko-fi.com/marcinzawalski).

The NegPy README follows, unchanged. It describes the features of both apps. Where it says NegPy, the app shows Baryta. The logo at its top is Baryta's, because Baryta replaces NegPy's icon file. Its download links, its Releases page and its support links are NegPy's own.

---

<div align="center">
  <img src="media/icons/icon.svg" width="96" height="96" alt="NegPy Logo"><h1>NegPy</h1>

  [![CI](https://github.com/marcinz606/NegPy/actions/workflows/ci.yml/badge.svg)](https://github.com/marcinz606/NegPy/actions/workflows/ci.yml)
  [![Release](https://img.shields.io/github/v/release/marcinz606/NegPy)](https://github.com/marcinz606/NegPy/releases)
  [![Downloads](https://img.shields.io/github/downloads/marcinz606/NegPy/total)](https://github.com/marcinz606/NegPy/releases)
  [![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

  [![Platform](https://img.shields.io/badge/platform-linux%20%7C%20macos%20%7C%20windows-lightgrey)](#getting-started)
  [![Film](https://img.shields.io/badge/film-C41%20%7C%20B%26W%20%7C%20E6-red?logo=googlephotos&logoColor=white)](docs/PIPELINE.md)
  [![Languages](https://img.shields.io/badge/languages-EN%20%7C%20日本語%20%7C%20한국어%20%7C%20中文%20%7C%20DE%20%7C%20VI%20%7C%20NB%20%7C%20IT-informational)](docs/USER_GUIDE.md)

  [![Python](https://img.shields.io/badge/python-3.13%2B-blue)](pyproject.toml)
  [![Rust](https://img.shields.io/badge/rust-negpy__core-orange?logo=rust)](negpy_core)
  [![GPU](https://img.shields.io/badge/GPU-WebGPU-005A9C)](docs/PIPELINE.md)
  [![Qt](https://img.shields.io/badge/UI-PyQt6-41CD52?logo=qt&logoColor=white)](https://www.riverbankcomputing.com/software/pyqt/)
  [![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
  [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

  [![Stars](https://img.shields.io/github/stars/marcinz606/NegPy?style=flat&logo=github)](https://github.com/marcinz606/NegPy/stargazers)
  [![Contributors](https://img.shields.io/github/contributors/marcinz606/NegPy)](https://github.com/marcinz606/NegPy/graphs/contributors)
  [![Discord](https://img.shields.io/badge/discord-join-5865F2?logo=discord&logoColor=white)](https://discord.gg/JySNzUWgwy)
</div>

NegPy turns scans of film negatives and slides into finished pictures. I wrote it because I wanted a tool made for film scans that does more than invert them. It models film and photographic paper, and adds the conveniences of a lab scanner. It runs on Linux, macOS and Windows. 

![NegPy main window](docs/media/0680.webp)

The [User Guide](docs/USER_GUIDE.md) covers every panel and control (the ⓘ on each panel opens it in the app). [PIPELINE.md](docs/PIPELINE.md) explains the math.

## Languages

The desktop interface supports English, Simplified Chinese (简体中文), Japanese (日本語), Korean (한국어), German (Deutsch), Vietnamese (Tiếng Việt), Norwegian Bokmål (Norsk bokmål) and Italian (Italiano). The panel guides are translated into all of them except Vietnamese. Choose a language in **Preferences → Interface → Language**, then restart NegPy. **System Default** follows your system language and uses English for unsupported languages. Missing panel translations fall back to English. Italian also has a [README](README.it.md) and [translated docs](docs/it/). See [CONTRIBUTING.md](CONTRIBUTING.md#translations) to update or add a translation.

## Features

### Conversion

* The orange mask is removed from each channel's own sensitometry: no camera profiles, no border color picking.
* The print is built in density space on an H&D curve (toe, straight section, shoulder) and graded in ISO-R points like darkroom paper.
* Auto Density and Auto Grade meter each frame to adjustable targets.
* Paper profiles from Ilford, Kodak, Foma and Fuji datasheets.
* Color negative, B&W and slide modes. Slides open as captured, with optional Auto Density and Auto Grade for faded film and HDR merging of bracketed exposures.

### Rolls

* The library is a list of rolls: imported folders, or virtual rolls built from any frames.
* Roll-wide defaults for film mode, crop, calibration, metering, raw decode, lens and metadata, with per-frame overrides.
* Roll Analysis gives every frame of a roll, or of a scene within it, the same baseline.
* Keep/reject triage, half-frame splitting, stitching, and search by metadata or (opt-in) content.

### Capture

* Film scanners: Plustek OpticFilm 8200i SE, 8200i, 8100 V2, 8300i SE, 7600i v1 and 7600i v2 over USB, Nikon Coolscan, Reflecta, Pacific Image, and anything SANE supports.
* Tethered camera scanning (macOS and Linux), including narrowband RGB captures with a [Scanlight](https://github.com/jackw01/scanlight) and a sub-pixel Trichrome merge ([guide](docs/CAMERA_SCANNING.md)).
* Flat-field correction, sensor calibration for narrowband light, and lens correction read from the file.
* Camera RAWs, TIFF, DNG, JPEG XL and scanner formats such as Pakon, Coolscan NEF, Flextight FFF and Noritsu.

### Editing

* Dodge and burn with polygon, oval and card-edge masks, each with its own strength, feather, contrast grade and tone limit.
* Dust, hair and scratch removal: automatic, from the IR channel or painted, keeping the film grain.
* Darkroom tools: test strips, ring-around, step wedge, zone overlay, spot densitometer and zone placement.
* Contrast mask, tilt and swing, edge burn, filed carrier and print mats.
* Lith, cyanotype and toners for B&W.
* GPU rendering through wgpu (Vulkan, Metal or DX12), and a multi-core CPU path in Rust that gives the same result.

### Output

* ICC color management, monitor profile detection and soft proofing.
* Export to JPEG, TIFF, PNG, WebP and JPEG XL, with borders, presets, contact sheets and [filename templates](docs/TEMPLATING.md).
* A flat 16-bit TIFF master for other editors, or a linear export that skips the pipeline.
* Gear and capture metadata written to EXIF and XMP.

### Your data

* Non-destructive: source files are never modified.
* Edits live in a local SQLite database keyed by file content, so files can move. Optional `.negpy` sidecars sit next to the scans.
* Undo history and named work prints survive a restart.
* [Keyboard shortcuts](docs/KEYBOARD.md) can be remapped.

## Getting started

The recommended way is to run NegPy from source: you get each fix as soon as it is on `main`, and your system shows no warning for an unsigned app. [CONTRIBUTING.md](CONTRIBUTING.md#development-setup) has the steps: install `uv` and `rustup`, then run `make install` and `make run`.

You can also download the build for your OS from the [Releases page](https://github.com/marcinz606/NegPy/releases). When a new version is out, a dot shows on the ⋯ menu, and **Update to vX.Y.Z…** in its Help menu installs it. The builds are not signed, so expect a warning on first run.

### Linux

Make the `.AppImage` executable with `chmod +x` and run it.

Optional, for SANE and camera scanning:
```
sudo apt install libsane        # Debian/Ubuntu
sudo pacman -S sane libgphoto2  # Arch
```

### Nix

```bash
nix run github:marcinz606/NegPy
```
Or add it as a flake input:
```nix
{
  inputs.negpy.url = "github:marcinz606/NegPy";
  outputs = { self, nixpkgs, negpy, ... }: {
    # negpy.packages.<system>.default
  };
}
```

### macOS

1. Open the `.dmg` and drag NegPy to `/Applications`.
2. Run `xattr -cr /Applications/NegPy.app` in Terminal.
3. Launch it.

Optional, for SANE and camera scanning ([Homebrew](https://brew.sh/)):
```
brew install sane-backends libgphoto2
```

To build the DMG, set `NEGPY_MACOS_ARCH=x86_64` (Intel) or `NEGPY_MACOS_ARCH=arm64` (Apple Silicon).

### Windows

Run the installer past the warnings.

Plustek OpticFilm scanners need the WinUSB driver, installed with [Zadig](https://zadig.akeo.ie/) in place of the SilverFast driver. See [PLUSTEK_WINDOWS.md](docs/PLUSTEK_WINDOWS.md). Camera scanning is not available on Windows.

## Data location

Everything is in `Documents/NegPy`. On Windows, if that folder is blocked, NegPy asks for another and suggests Local AppData. `NEGPY_USER_DIR` overrides both.

* `edits.db`: your edits.
* `settings.db`: app settings.
* `cache/`: thumbnails. Safe to delete.
* `export/`: default export folder.
* `icc/`: paper and printer profiles.
* `override.toml`: startup overrides (below).

## Troubleshooting

If NegPy crashes on startup or renders wrong, edit `override.toml` (written on first run). Most `[performance]` values are also in Preferences (`Ctrl + ,`), but the file wins.

```toml
[rendering]
# Options: "auto", "vulkan" (Linux/Win), "dx12" (Win), "metal" (macOS), "cpu"
backend = "vulkan"

[display]
# Qt scene-graph backend. Options: "auto", "vulkan", "d3d12", "metal", "opengl", "software"
qt_rhi_backend = "auto"

# Window system plugin (Linux only). Options: "auto", "xcb", "wayland"
qt_platform = "auto"

[performance]
# Cap GPU texture size in pixels — useful on low-VRAM cards. "auto" = no limit.
max_texture_size = "auto"

# Force HQ preview on/off. Uncomment to override saved preference.
# force_hq_preview = false

# Long edge of the interactive preview in pixels (512-8192). Higher is a sharper
# canvas and more VRAM per frame.
# preview_render_size = 1600

# Preview cache size — keeps recently-viewed photos in memory for instant navigation.
# Lower these on low-RAM machines. Uncomment to override defaults (~1.2 GB / 8 photos).
# preview_cache_max_bytes = 1200000000
# preview_cache_max_entries = 8

[logging]
# "debug", "info", "warning", "error"
level = "info"
```

`backend = "cpu"` turns GPU rendering off if the GPU backend crashes.

## More

* [Roadmap](docs/ROADMAP.md)
* [Changelog](docs/CHANGELOG.md)
* [Contributing](CONTRIBUTING.md)

## License

[GPL-3](LICENSE).

## Support

If you like NegPy, buy me a roll of film so I have more test data :)

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/marcinzawalski)
