# Baryta

<img src="media/icons/icon.svg" width="96" height="96" alt="Baryta logo">

**Film negatives, printed the easy way.** Free for macOS, Windows and Linux.

**[Download Baryta](https://github.com/f-loren/Baryta/releases/latest)** · [Website](https://f-loren.github.io/Baryta/) · **English · [Italiano](README.it.md)**

<img src="docs/media/readme-banner.webp" width="100%" alt="The Baryta website: the title Film negatives, printed the easy way, above a contact sheet of a roll with frames circled in red">

Baryta converts scans of film negatives and slides into finished pictures. It is a fork of [NegPy](https://github.com/marcinz606/NegPy) by [marcinz606](https://github.com/marcinz606) and the NegPy contributors. Baryta keeps NegPy's engine and gives it a simpler interface for people who scan their own film with a film scanner or a camera.

The aim is the same quality with fewer steps. Every conversion, every control and every export of NegPy is in Baryta, and a picture edited with the same settings gives the same pixels.

Download the installer for macOS (Apple Silicon or Intel), Windows or Linux (AppImage) from the [latest release](https://github.com/f-loren/Baryta/releases/latest), or run Baryta from source (see **Run Baryta** below).

The Mac build has no Apple signature. If macOS blocks Baryta at the first start or after an update, open **System Settings > Privacy & Security** and click **Open Anyway**.

## What Baryta changes

Baryta changes only the interface. The image pipeline, the file formats and the scanner support are NegPy's.

* **Four steps**: Library, Pick, Develop and Export sit in one bar at the top. Pick shows the roll on the Light Table, Develop shows one frame.
* **Develop in three steps**: Tone, Color and Finish. Each step opens with its title, a line of help and its test strip, then the main controls. Less common settings are behind one More Adjustments fold.
* **Plain names**: the controls have everyday names, for example Brightness for Print Density.
* **A new roll opens converted**: an imported roll opens on the Light Table with every frame converted. The first frame you open shows the Test Strip, so you start by picking a version by eye.
* **Tools beside the photo**: Crop, Dust, Clone and Dodge sit in a column on the left of the photo. A tool takes the panel for its own settings until you click Done.
* **Night and Day**: a slate Night appearance and a lighter gray Day appearance, both dark, chosen in Preferences. A gray glass of the photo shows behind the panels, and on macOS the title bar takes the panel color.
* **Larger type and buttons**: four text sizes, 36 px buttons, and icons with their names under them.
* **Laboratory**: NegPy's full cards stay available. Turn on Preferences > Show Laboratory.
* **Updates install themselves**: a new version downloads in the background and installs when you close Baryta. Turn it off in Preferences.

Each new NegPy release merges into Baryta automatically when the tests pass ([NegPy Sync](.github/workflows/upstream-sync.yml)). A merge that needs a person opens an issue. NegPy's files keep their text, so the merges stay clean: the name Baryta and the plain control names replace NegPy's at display time.

## What Baryta does

Baryta has every feature of NegPy:

* **Conversion**: color negatives (C-41), black-and-white negatives and slides (E-6), with models of film and photographic paper.
* **Rolls**: settings for a whole roll, with changes for each frame, and keep or reject triage.
* **Capture**: film scanners and tethered camera scanning, straight into a roll.
* **Editing**: tone and color, dodge and burn, dust and scratch removal, darkroom test strips, lith, cyanotype and toners.
* **Output**: export to JPEG, TIFF, PNG, WebP and JPEG XL with ICC color management, borders and contact sheets.

The [User Guide](docs/USER_GUIDE.md) tells what each panel and control does. The ⓘ on each panel opens its part of the guide in the app. [PIPELINE.md](docs/PIPELINE.md) gives the math of each step.

The interface is in English, Simplified Chinese, Japanese, Korean, German, Vietnamese, Norwegian Bokmål and Italian. Select the language in **Preferences → Interface → Language**, then start Baryta again.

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

The sample photos in the banner are by Kojotisko, dedicated to the public domain (CC0 1.0); sources in [site/media/CREDITS.md](site/media/CREDITS.md).

If Baryta is useful to you, support the author of NegPy: [buy marcinz606 a roll of film](https://ko-fi.com/marcinzawalski).

The original [NegPy README](NEGPY_README.md) is in this repository, without changes. It gives the full feature list, the system requirements for scanners and the `override.toml` settings for GPU problems. Its download and support links are NegPy's own.
