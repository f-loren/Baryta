# CLAUDE.md

Guidance for Claude Code in this repository. It holds rules and traps the code does not show; read the code for how a module works.

> **Keep this file current.** A change that alters stage order, the feature pattern or the commands updates it in the same change.

> **Keep the user docs current, in the same change.** `docs/USER_GUIDE.md` covers every panel and control and is **rendered in-app**: each panel's ⓘ opens the section marked `<!-- panel:<key> -->`, so a stale doc is a stale in-app guide. Update it when a control is added, renamed, retired or given a new range or default. Retiring a control deletes its prose. **Writing** below sets its voice and budgets. `docs/PIPELINE.md` covers what each stage does to the pixels: update it when stage order, the math, a mirrored constant or a default changes.

> **Keep the translations current, in the same change.** Wrap every user-visible string in `tr` (`mark` for a lookup key). A change that adds or rewords display text runs `make translations` and fills every registered catalog. A `docs/USER_GUIDE.md` change runs `make translations`, updates the same panels in each `negpy/translations/USER_GUIDE.<locale>.md` and sets their `src:` hash. The `update-translations` skill has the steps; `tests/test_i18n.py` fails on a missing entry, a bare display string or a stale guide panel, and prints the fix. Translate a label for its use, not its dictionary entry: read the call site, because a homonym (Draw, Free, Stop, Order, Stock, Capture, Grain, Feather) has a wrong sense in every language, and a button is a short noun or verb, never a polite sentence.

> **Leave `docs/CHANGELOG.md` alone unless asked.** It is written per release, not per change.

## Commands

```bash
make run          # Launch the desktop app
make run-sim      # Launch with a simulated camera, Scanlight and film scanners
make all          # format + Rust checks + lint + type check + tests (run before committing)
make rust         # cargo fmt --check + clippy -D warnings + cargo test for negpy_core
make test         # pytest only
make lint         # ruff check
make type         # ty check (not mypy)
make format       # cargo fmt + ruff format + autofix
make translations # Extract translation sources and preserve existing translations

# Single test
uv run pytest tests/test_exposure_logic.py::test_name -v
```

All commands run through `uv run`; never invoke pytest/ruff/ty directly. `uv run` compiles `negpy_core` again after a Rust file changes (`tool.uv.cache-keys`). Run `make format` before committing; if it reformats unrelated files, commit those as lint fixes.

## Architecture

NegPy is a film-negative processing desktop app (PyQt6 + WebGPU). Images flow through a multi-stage pipeline implemented twice, CPU (numpy and `negpy_core`) and GPU (WGSL via `wgpu`), which must stay in numerical parity.

### Data model

`WorkspaceConfig` (`negpy/domain/models.py`) is a frozen dataclass of per-feature configs and the single source of truth for an edit. Change it via `dataclasses.replace`, never mutate. `to_dict`/`from_flat_dict` serialize to one **flat** key namespace, so a duplicate field name across sub-configs silently clobbers.

Edits persist in SQLite (`edits.db`, keyed by content hash), optionally mirrored to `.negpy` sidecars. The DB wins; a loaded sidecar is promoted into the DB.

**Migrations** (`negpy/domain/migrations.py`) hold every legacy fixup for persisted configs, never inline code in `from_flat_dict`. Renaming or removing a config field, or retiring an enum value, means one entry there (`KEY_RENAMES`, `DROPPED_KEYS`, `RETIRED_EXPORT_FORMATS` or `migrate_flat_config()`). Only a fixup that must run on every construction stays in a `__post_init__`. The module imports nothing from `models.py`, which imports it, so use string literals. Migrations that rewrite rows need a repository and live in `services/assets/migrations/`, one module each.

**Bump `BOUNDS_VERSION`** (`features/exposure/normalization.py`) in any change that alters measured bounds for unchanged settings, together with `THUMBNAIL_RENDER_VERSION`; `test_a_changed_bounds_analysis_bumps_bounds_version` fails on an unbumped one.

**Fingerprint cache** (`kernel/image/hash_cache.py`): `file_hashes` reuses a stored fingerprint while a file keeps its path, size and mtime. The app enables it at startup (`hash_cache.db` beside `edits.db`); tests and headless renders run without it. A file written in the last two seconds is never stored.

**Composite membership** (`services/assets/composites.py`): the files of a stitch or HDR merge are a user decision that no file records. It is stored per primary path and lives until the composite is dissolved. `_persist_session` upserts, never rewrites: the open files are one folder, the store is all of them.

**Rolls** (`services/assets/rolls.py`): a Roll is the Library's only unit; folders are an import mechanism, not a live view. A roll holds defaults for some cards (`ROLL_DEFAULT_FIELDS`, one `(config section, fields)` pair per card; `controls_panel._SECTION_CARDS` for a section that drives two cards). A frame that diverges is locked on that card until Roll pushes it back out. A card holds the roll's or the rig's values, never one frame's crop or placement: the crop and its settings, rotation, easel movements and capture frame number stay per-frame.

**Roll-scoped edit fork**: a photo in more than one Roll has one edit, unless a per-frame fork gives it its own edit for one Roll. A fork is the content hash suffixed `#roll:<id>` (`roll_edit_hash`), like a half-frame's `#N`. Triage marks and legacy-hash migration strip the suffix (`unforked_hash`), because they belong to the physical scan.

**Film edge print** (`services/film_edge/`): a stock's own marks, DX number and respool source (`prints_as`) are the `edge` object in `gear/film_stocks.json`, and each entry names its `source`. The `edge-print-from-photo` skill adds a stock from a photo of the film.

### negpy_core (Rust)

`negpy_core/` is a PyO3 extension (abi3-py313, maturin, a `uv` workspace member) that holds every CPU kernel. It is the source of truth for CPU pixels; the GPU shaders follow it through the parity tests.

- A kernel's Python entry point keeps its NumPy-style signature and calls into `negpy_core`. No Python implementation, runtime switch or fallback sits beside it.
- Core code in `src/<area>.rs` takes slices or `ndarray` views and plain numbers, never config. `src/py/<area>.rs` holds only the wrappers: dtype, shape and contiguity checks, `py::detach` around the work, errors as Python exceptions. No panic crosses into Python.
- `cargo test` builds without Python: PyO3 is behind the `python` feature, which maturin turns on.
- Pure Rust: no dependency compiles C or C++ (`deny.toml` bans `cc`, `cmake`, `pkg-config`, `bindgen`). Codecs that need C stay on their Python wheels. A new crate's license goes in `NOTICE.md`.
- No `unsafe` except SIMD, each with a reason. Names mirror the Python names.
- `mul_add` is one instruction only on a CPU with FMA; the release baseline has none, so a loop that uses it takes `#[multiversion(targets("x86_64+avx2+fma", "aarch64+neon"))]`. `mul_add` is exactly fused on every path, so the bits never depend on the CPU.
- Hot loops: an element-wise pass goes through `par_zip` (rayon blocks; `par_iter_mut().zip` makes a task per element), and its closure is `move`. A capture read through a reference can alias the output, so LLVM reloads it per element and does not vectorize.
- A float-to-int `as` cast saturates, and LLVM leaves such a loop scalar. Clamp first, then take the integer part as `convert.rs::trunc_bits` does (add 2^52, read the low bits).
- **Pinned output**: a kernel's output is deterministic and the same on every release OS. `tests/test_core_same_bits.py` (run on each OS by `ci.yml` job `native`) and the pins in `tests/test_core_*.py` hold output hashes (`tests/core_pin.py`). A change that moves the bits updates its pins in the same change and follows the `BOUNDS_VERSION` and `THUMBNAIL_RENDER_VERSION` rules. Direct oracles against one `cv2` or NumPy call stay where a kernel copies a library primitive; the `cv2` ones run on Linux x86-64 only (`tests/core_oracle.py`). Kernels that replaced NumPy code keep its arithmetic, so keep it when editing them: the linear percentile (virtual index in f64, interpolation in f32, the `t >= 0.5` branch from the upper value), float32 sums in NumPy's order, NEP 50 promotion (a Python float joins float32 math as float32), Python `round` ties to even. No fast-math. Threads only over independent outputs, or integer reductions, so the core count never changes a result. A reduction with a large accumulator takes one chunk per thread (rayon's `fold` makes one per split job) and enough work per chunk to repay clearing and merging it.
- `negpy_core` holds every CPU kernel; NegPy has no Numba and imports no `cv2` (`tests/test_no_cv2.py`). opencv-python is only a dev dependency: the tests use it as their oracle. Every binding runs its work through `py::detach(py, n, f)`, never `py.detach`: it releases the GIL, keeps work under 64K elements on the calling thread and enters the all-core pool once per call (`tests/test_core_ir.py` checks). A thread marked by `negpy_core.set_background_thread(True)` (the thumbnail refresh) enters a pool of a quarter of the cores (at least two) instead, so the live preview keeps the rest. The app has no single-core mode.
- Transcendental functions (`log10`, `exp`, `pow`, ...) in array loops come from `src/mathf.rs` (branch-free, so they vectorize; `libm` is too slow there), scalar ones from the `libm` crate. Both give the same bits on every CPU.
- A speed change keeps the output pins and is never slower with every core in use, as users run the app.

### Pipeline

- **CPU**: `DarkroomEngine.process()` (`negpy/services/rendering/engine.py`): base (geometry + normalization) → exposure (incl. dodge/burn) → clahe → lab → alt process → toning → crop → finish. The first four stages are cached per config-hash via `_run_stage()`. Base and exposure route on `process.path.render_path`: `PRINT` runs `features/exposure/`; `TRANSFER` and `POSITIVE` run `features/transparency/`. `features/exposure/` holds no slide branch and never imports `features/transparency/` (`tests/test_slide_separation.py`).
- **GPU**: `GPUEngine` (`gpu_engine.py`) runs the same stages as WGSL compute shaders from `negpy/features/<name>/shaders/`, with its own config-diff change detection. `ImageProcessor` tries GPU first and falls back to CPU. Export runs full-res with CPU stage caching off.
- **Source bakes** (flat-field, sensor unmix, every defect repair) run on the linear source before either engine, so a bake needs no shader and has parity for free. Each bake folds a token into `source_hash` to invalidate the engine cache.
- **Working space**: scene-linear internally; the Adobe RGB 1998 TRC (a pure 563/256 power) is the final engine step. Lab/toning compute CIELAB directly from linear, D65. Saturation scales chroma in Oklab and holds L*, which the GPU sharpen state depends on. Every luma weighs channels by `LUMA_*` (`domain/types.py`), the Adobe RGB luminance row rounded so that it sums to exactly 1: a set that does not makes a gray's luma differ from its value. Adobe RGB, not a wide gamut, because ProPhoto's imaginary primaries inflate chroma in saturation and toning.

`docs/PIPELINE.md` describes each stage's behavior and controls in depth.

### Feature pattern

Every feature lives in `negpy/features/<name>/`:

- `models.py`: frozen dataclass config with defaults
- `logic.py`: pure functions on numpy arrays
- `processor.py`: thin wrapper with `process(img, context) -> ImageBuffer`
- `shaders/<name>.wgsl`: optional GPU compute shader

`features/transparency/` has no `models.py`: its controls are Exposure and Process fields, and `tests/test_slide_separation.py` classifies every new `ExposureConfig` field. `features/altprocess/` holds only the shared `AltProcessConfig` of the mutually exclusive lith, cyanotype and Sabattier stages.

### Desktop (MVC)

- `AppController` (`desktop/controller.py`) is the single controller; all UI interactions call it, and it emits `config_updated` / `image_updated`. `AppState` (`desktop/session.py`) holds session state. Heavy work runs in QThread workers (`desktop/workers/`).
- **Baryta's own interface** (`negpy/desktop/baryta/`, `BARYTA_UI=new` until it replaces MainWindow): its own window over the same controller. It reads `controller.state`, writes through the controller and session, and never imports from `desktop/view/` except the canvas, the dialogs it opens, the shortcut registry, the Laboratory's cards and NegPy's Scan and Scanlight panels, which Import (`baryta/import_sheet.py`) holds until Baryta draws its own. A roll Import sees for the first time renders every frame with its edit once the quick previews are in. Every color and size is in `baryta/tokens.py` (Night and Day); each control paints itself, so NegPy's stylesheet never reaches it (`tests/test_baryta_ui.py`). Export (`baryta/export_sheet.py`) writes NegPy's export settings and calls its export; the Laboratory (`baryta/laboratory.py`) shows every NegPy card from one `ControlsPanel`; ⌘K and the ⋯ menu share one command list (`baryta/commands.py`). `tests/baryta_registry.json` names Baryta's place for every config field and every public controller and session method: a NegPy release that adds one fails `tests/test_baryta_registry.py` until it gets a place (`laboratory` until Baryta draws it).
- **Internationalization** (`kernel/system/i18n.py`): the saved `ui_language` loads before desktop modules import, so module constants translate on import and a language change needs a restart. Keep enum values, settings keys, paths and user text untranslated; a translated choice keeps the stored value in its item data. Ship new catalogs and guides in `build.py` and package data. Baryta's plain control names (Brightness for Print Density) replace NegPy's at display time (`kernel/system/brand.py`, `translations/baryta_names.json`, on from `main.py`): source strings, catalogs and guides keep NegPy's names, so tests read NegPy's names and `tests/test_baryta_names.py` flags a name no NegPy string uses.
- **Zones** (`sidebar/baryta_zones.py`): the one table of where each NegPy card, group and Frame tab shows in Baryta, and of the NegPy methods the layer replaces on an instance; a new replacement gets a line there. A moved card changes it there; `tests/test_baryta_zones.py` fails when NegPy adds, renames or drops a card, group, tab or replaced method.
- **Top bar** (`widgets/baryta_top_bar.py`): the four steps in one segment, the open frame, Undo, Redo, Crop (Laboratory layout only), Before / After and the canvas bar's own ⋯ button, which moves there, so the window has one ⋯ menu. Its Reset Settings becomes Reset This Photo…, which asks first. The Find field above the column hides (`find_from_the_menu`), and Frame Info starts off. Every button, field and segment is 36 px: `button_pad_y` sets the panel buttons, `BAR_BUTTON_HEIGHT` the canvas bar.
- **Title bar** (`view/baryta_title_bar.py`): the app asks for the dark color scheme. On macOS the window draws its ground under a transparent title bar and insets its content by the safe area; on Windows 11 the caption takes `bg_dark`. Linux keeps the desktop's title bar.
- **Type** (`theme.BARYTA_TYPE`): four sizes, 26 a step's title (`font_size_display`), 18 a group (`font_size_header`), 15 text and controls (`font_size_base`), 13 captions; nothing smaller. A control's icon is `THEME.icon_size` (20), which the app style also gives buttons, menus and lists (`PM_ButtonIconSize`, `PM_SmallIconSize`).
- **Develop** (`sidebar/baryta_develop.py`, `canvas/baryta_tool_rail.py`): Baryta's own Develop over NegPy's cards, unless Preferences > Show Laboratory (`SHOW_LAB_SETTING`) keeps the layout below. The roll line, Analysis and the steps (Tone, Color, Finish) stay at the top, the step's buttons at the bottom. A step's page is a title row (its card's ⓘ, a ⋯ menu of the card's and tab's header buttons, Auto on Tone), a line of help, the proof strip, Refine and the card's controls; the card's header hides. A second-level setting goes behind the page's one More Adjustments fold (`_page_fold`), never on a page of its own. The tool rail beside the photo (Crop, Dust, Clone, Dodge) arms a canvas tool; an armed rail tool takes the column for its card's page with Clear All and Done, and the pill over the photo keeps only the hint. Dust is a rail tool, so `TAB_ZONES` puts Retouch in the `rail` zone.
- **Tool pill** (`canvas/baryta_tool_pill.py`): an armed canvas tool's row (NegPy's `_tool_row`, with Done) moves into a pill over the bottom of the photo, beside the navigator or above it where the row does not fit, and the bar under the photo keeps its own row, Zoom by default (`BARYTA_DEFAULTS`). `seed_defaults` replaces a stored value equal to an entry in `FORMER_DEFAULTS`, so a changed Baryta default reaches users who never set it.
- **Glass** (`view/baryta_glass.py`, Preferences > Glass, on by default): MainWindow paints a blurred, veiled gray copy of the open frame (gray, so a warm frame never tints the panels), and the app stylesheet clears the containers of the top bar, the column, the bar under the photo and the strip (`.QWidget` class selectors, so a control keeps its fill). The canvas keeps the user's ground. `AMBIENT_CAP` darkens the frame and `GROUND_ALPHA` covers part of it, so text holds 4.5:1 over a white frame in both appearances (`tests/test_baryta_glass.py`).
- **Layout A** (`sidebar/baryta_column.py`, the Laboratory layout and the base Develop builds on): MainWindow calls `apply_column_layout` after RightPanel builds. It hides the group tabs, moves the Roll tab's cards into the Develop column and wraps `_switch_group`, so the `roll` key opens Develop. The Frame tabs share the column's scroll, in a stack sized to the tab in front. The Geometry tab has no tab button: `right.crop_view` shows it in place of the column (the top bar's Crop, Draw, a jump to its cards) and wraps `_switch_tab` and `reveal_widget`. Favorites and History have no tab button either: the toolbar's ⋯ menu opens them (`add_tabs_to_menu`), so Tone, Color, Finish and Dust fit in one row. The column runs the Roll line (the film and rig in words), then the tabs. Its Roll button opens the Roll sheet (`right.roll_sheet`) in place of the tabs: Setup, Apply to Roll, Roll Matching, Presets and the Laboratory fold (`right.lab_fold`) with the other roll cards. A jump to a sheet card opens the sheet, and the fold when the card is in it. Under the column, `baryta_steps.DevelopSteps` walks the four tabs: Back (Copy from Previous on Tone) and Next, then Next Photo or Export. The column never scrolls sideways: a row that leads with a label and does not fit puts the label above it (`_RowWrap`). Brightness, Shadows and Highlights are inverted sliders, so every Tone slider grows lighter or harder to the right; their values stay NegPy's density. The Test Strip's columns follow: `brand.strip_lighter_to_the_right` reverses `STRIP_DENSITIES` at startup, so read the ladder from the module, never a copy imported earlier. A closed Analysis card draws the histogram in its header and keeps the zone strip under it. A card header always shows its buttons; in Develop each shows a larger icon over its name (`baryta_develop._labeled_header`), so a closed Analysis card draws its histogram over the zone strip instead. The panel is never narrower than `PANEL_WIDTH`, so the four tabs and a three-tool row keep their labels. `baryta_layout.arrange_cards` moves a control only inside its own card, because a card's Reset, edited marks and roll values cover its config section. The Combined card layout (`baryta_combined.py`, Preferences > Card layout) is the one exception: a moved control takes its Reset, edited count and held-eye compare to its new card, and Apply to Frames and Copy Card Settings keep NegPy's sections.
- **Icons** come from one family, Phosphor. Code asks for Font Awesome and Material names, and `styles/baryta_icons.py` (`use_phosphor_icons`, called in `main.py` before the views import) maps each to a `ph.` name, so a new icon name gets a table entry (`tests/test_baryta_modernize.py` checks the names exist). A solid glyph (a dot, a filled star) maps to the `-fill` name.
- **Contact sheet** (`baryta_contact_sheet.py`): the Light Table's delegate, row gaps and selection outline replace the film-strip look after FileBrowser builds them. The Film Strip keeps NegPy's look.
- **Stay mergeable with NegPy**: `modern_dark.qss` stays as NegPy ships it; Baryta's rules are in `styles/baryta.qss`, which `load_stylesheet` appends. `tests/test_negpy_surface.py` holds NegPy's groups, tabs, cards and sidebar controls (`tests/negpy_surface.json`) and fails when a release changes them: check how Baryta shows the change, then run `uv run python tests/test_negpy_surface.py`.
- Baryta's own defaults (no first-run tour, no Load Roll question, Analysis closed) are `brand.BARYTA_DEFAULTS`, saved at startup where the user set nothing. Scan shows in the ⋯ menu only after Preferences > Show Scan.
- A roll imported for the first time opens on the Light Table, and `view/baryta_import.py` renders every frame with its edit once the quick previews are in. The first frame opened from it shows the Test Strip.
- Automatic thumbnails never use a full camera RAW demosaic: loaders bound the decode in `load_bounded_preview(...)`.
- **Bump `THUMBNAIL_RENDER_VERSION`** (`services/assets/thumbnail_fingerprint.py`) in any change that alters rendered pixels for unchanged settings, a changed default included (`test_a_changed_default_bumps_the_render_version`). Compare against main, not against earlier commits on the branch: a branch bumps it at most once over main. A config section that never reaches the pixels belongs in `NON_PIXEL_SECTIONS`; an export-only or label field in a hashed section belongs in `_UNHASHED_FIELDS`.
- The Film Strip grid (`ThumbnailGridView` in `files.py`) owns click selection: it reads Shift/Ctrl once, at press. Never call `setSelection` or rely on the base class's mouse handling there, because `QAbstractItemView` reads fresh modifiers at each stage.
- **Shortcuts**: `REGISTRY` in `shortcut_registry.py` is the single source of truth for every binding, dispatched through the action map in `keyboard_shortcuts.py`. **Any new user-facing toggle, tool or action gets a registry entry.** Leave `default_key` empty instead of inventing a conflicting one: the same key on two actions makes Qt fire `activatedAmbiguously` and both go dead. Run `uv run python -m negpy.desktop.view.keyboard_doc` after a registry change (`docs/KEYBOARD.md` is generated). Copy that names a key reads it through `key_for`/`label_with_shortcut`, never as a literal. A shortcut-bearing tooltip comes from `tooltip_with_shortcut`: the action ids it hides in the tooltip drive Shortcut Hints (`view/shortcut_hints.py`).

## Adding a new feature

1. Create `negpy/features/<name>/` with `models.py`, `logic.py`, `processor.py`
2. Add a field to `WorkspaceConfig`; update `to_dict`/`from_flat_dict` (watch flat-namespace collisions)
3. Insert a `_run_stage(...)` call in `DarkroomEngine.process()`
4. For GPU: add a WGSL shader, wire it into `GPUEngine` (shader path + stage index + change detection), and add the feature's `shaders/` dir to `build.py` (`--add-data`)
5. Add a sidebar and register it in `ControlsPanel`, building every control from the factories in **UI conventions** below. Sections come from `widgets/collapsible.make_section`; mark the panel's `docs/USER_GUIDE.md` section with `<!-- panel:<key> -->` above the heading to get the ⓘ guide
6. If it adds a toggle/tool/action, add a `REGISTRY` entry in `shortcut_registry.py` plus its action-map entry in `keyboard_shortcuts.py`
7. Add unit tests; if the feature has both CPU and GPU paths, add a parity test (pattern: `test_gpu_curve_parity.py`)
8. Document it: the panel and its controls in `docs/USER_GUIDE.md`, the stage's behavior and math in `docs/PIPELINE.md`; translate the new strings and guide panel

## UI conventions

**A new control reuses an existing one. It never introduces a new look.** Call the factory of the closest existing control with the same tokens; copy nothing. A new size, color, width, spacing value, button shape or toggle idiom needs the user's agreement first: the panels share one tab stack, so a private look shows beside the shared one.

- **Controls come from a factory** in `styles/templates.py`, never a bare `QPushButton` + `setStyleSheet`.
  - `tool_toggle`: icon-only or icon+label toggle. `clearable_tool_toggle`: one whose tool leaves a saved result, with an inline × that clears it.
  - `labeled_toggle` (checkable) and `labeled_action`, its one-shot twin; `primary=True` for the panel's one call to action. A factory puts the gap between icon and label (`icon_text`), so a label never starts with a space.
  - `icon_button`: icon-only action. `header_button`: a section header's flat icon, a bar button tall with a `HEADER_ICON_SIZE` icon; in a tab header's track it fits inside the track.
  - `gradient_icon(name, sweep)`: for the one icon in a row that must stand out. Every sweep is a named constant beside `RGB_SWEEP` with one meaning; `clipping_sweep` takes the Color vision pair, as the Clipping Overlay does.
  - `field_label` / `field_row`: a label beside a combo or entry. `hint_label`: a line of help under a control. `section_subheader` for grouping; `header_actions` puts labeled actions on its row, `header_row` icon-only ones.
  - `CollapsibleSection`: a panel section, and the only reset affordance.
  - `CompactSlider`: one slider per row, never two side by side. Name and value share the top line and the track runs under them: a 6 px `slider_track` bar, filled with `slider_fill` from the default to the handle, with a `text_primary` tick at the default (`_NoScrollSlider.paintEvent`). The handle is a solid `slider_handle` knob with an edge of panel ground (a filter or hue color where the slider has one).
  - `SliderGroup`: a rail under the control its members depend on (Separation Damping under Dye Separation, or the settings a toggle above turns on). The main control stays outside the rail; peers of equal rank get no rail.
  - Folds (`widgets/fold.py`) keep fine-tune controls out of the first view: `rail_fold` puts a rail behind a chevron on its parent's row, `group_fold` a group behind its sub-header. A fold starts closed (`default_open` for the few that start open) and remembers the user's state per key. Gate the fold's `content`, never the fold. A folded rail whose members do nothing while the parent is at neutral stays and grays out (Separation Damping at Dye Separation 1.0). An unfolded one shows only while the parent acts (`show_while`, Vignette Size at Burn 0).
  - `SegmentedChoice` (two to four short, fixed choices in view) and `StepCombo` (a longer list, a device-decided list, or a setting that need not stay in view) for every mutually exclusive choice, never a row of exclusive toggles and never radio buttons (`tests/test_no_radio_buttons.py`).
  - `StepCombo` for every dropdown (`StepCombo.of(labels, tooltip, data)`), never a bare `QComboBox`; an editable combo stays a `QComboBox`. A `MenuButton` opens a menu of actions, not a choice.
  - Every on/off choice is a toggle (`labeled_toggle`, or `tool_toggle` with `align_left` for a list of options), in a panel, a dialog or a list alike. The app has no checkbox: `templates.box_toggle` is the one `QCheckBox`, drawn as a toggle, because `QMessageBox.setCheckBox` takes nothing else (`tests/test_toggle_look.py`).
  - A number field is typed into: every `QSpinBox` and `QDoubleSpinBox` sets `ButtonSymbols.NoButtons` (`tests/test_no_spin_buttons.py`).
- **Type**: the `font_size_*` tokens in `styles/theme.py`, read in QSS as `@font_size_basepx`. Never a literal size in a stylesheet string or a `setPixelSize`.
- **Sections**: a `CollapsibleSection` sits on the panel ground with no card fill or edge; a `border_input` hairline over its header splits it from the one above. A chart well has no edge either, and the Analysis plot draws its baseline but no grid.
- **Color**: `text_primary` body, `text_secondary` secondary copy, `text_hint` captions, `warn_amber` advisories, `error_text` error copy, `error` invalid input and error marks, `status_success` a good state. `text_muted` is the **disabled** gray, never on text a user has to read. Every color is a token (`tests/test_theme_tokens.py`). `ThemeConfig` keeps NegPy's defaults so upstream theme edits merge clean: Baryta's Night is `theme.NIGHT_COLORS` and `BARYTA_SPACING`, and a token only Baryta reads goes in the Baryta block at the end of the class. A value computed from `THEME` at import is computed again in `apply_appearance`. The Day appearance overrides tokens from `theme.DAY_COLORS` at startup, so a surface or text token added there keeps 4.5:1 for text on the Day gray (`tests/test_appearance.py`). A view that tells marks apart by hue alone reads them from `styles/color_vision.py` (`palette_for(state.color_vision)`) and repaints on `session.color_vision_changed`.
- **Selection**: a chosen item (checked toggle, segment, tab, current row, checked menu item) takes a chip with no edge: a right-panel tab (`PanelTab`) the `tab_chip` fill with `tab_chip_text` (the raised `bg_selected` gray; NegPy's default is its accent), a `SegmentedChoice` segment the raised `bg_selected` gray, a checked toggle `bg_checked`, a neutral gray (`_hover` on hover). An icon that is on is `text_primary`, off `text_hint`, disabled `text_muted`. A selected frame on the Film Strip takes a `border_checked` mat over its border (`border_checked_hover` on the open frame); on the Light Table (`baryta_contact_sheet.py`) the same tokens draw a 2 px outline off the picture. Both are neutral ink in Day. Hover, the arrow-key row and keyboard focus (`border_focus`) are neutral. Nothing is bright red but an error and the red channel (`tests/test_toggle_look.py`): a mark on the photo is `mark_photo` white on a `mark_shadow` edge or plate (`templates.with_alpha` for a translucent token), a primary action is `bg_primary` with no edge (its hover `bg_primary_hover`), and an edited control's dot is `mark_edited`. The accent fill is for the primary action only (Export, Done, Open a Folder). `bg_primary` is a light paper tone, so text and icons on it take the dark `text_on_accent`, and `text_on_accent` is never a light mark: a light mark is `mark_photo` or `text_primary`. A button at rest is a raised `bg_header` fill with no edge (`bg_selected` on hover), a sub-header's buttons (`header_actions`, `header_row`, `group_fold`) included; only a card header's own icons (`header_button`) and the canvas bar's buttons are flat (`setFlat`), the bar's in one track per group. A `QToolButton` outside the bar takes the `boxed` property, because the plain one is flat.
- **Geometry**: `ICON_BUTTON_WIDTH`, `FIELD_LABEL_WIDTH`, `default_button_height()` and the `THEME.space_*` scale; every box on the canvas bar (a track, a field, a segmented control, a primary button) is `BAR_BUTTON_HEIGHT`, so a button inside a track takes `BAR_TRACK_BUTTON_HEIGHT`; icons take `BAR_ICON_SIZE`. The canvas strip and the Find row share `TOP_ROW_HEIGHT`. A row that needs a width already has one. A panel body has no side inset of its own; the section card insets.
- **Slider metadata**: unit in `unit=` (a space before a word, none before a symbol), never in the label; decimals from `step`/`precision`.
- **Dialogs**: a footer calls `templates.pin_dialog_default(default, *others)` (`pin_button_box` for a `QDialogButtonBox`). Verbs: **Cancel** before one action verb (OK for a plain form, else Apply, Save, Scan); **Close** alone on a view-only dialog. Delete confirmations go through `view/confirm.py`. A resizable dialog takes a keyword-only `repo` and ends `__init__` with `remember_dialog_geometry(self, repo, "<name>")`; a fixed-size one calls `setFixedWidth`/`setFixedSize`. `tests/test_dialog_footers.py` and `tests/test_dialog_geometry.py` walk every dialog.
- **Labels**: control names in Title Case ("Dye Separation"); a label beside a combo/entry in sentence case ("Film stock"). The same concept takes the same words in every panel, so grep for the words before you write a new label.
- **Copy**: every user-visible string goes through `tr`. American spelling in strings and `docs/`. Buttons, menu items and dialog titles are Title Case; a message-box title is the feature name. An item that opens a dialog, picker or confirmation ends in `…` (the character; `tests/test_ui_copy.py`). The feature is "Flat Field". No emoji.
- **Tooltips**: every control gets one, within the budget under **Writing**. A shortcut-bearing widget is tooltipped in `controls_panel.apply_shortcut_tooltips()` only; a local `setToolTip` there is overwritten.
- **Hide or gray out**: hide a single control the frame's film or mode can never use. Gray out a group or a whole panel the mode cannot use, under one `hint_label` that says why. Gray out a control that waits on a toggle or resource on the same frame, or a folded rail that waits on its parent; an unfolded rail that waits on its parent hides instead (`show_while`).

If no existing control fits, say so and propose the addition. Do not ship a one-off.

## Writing

All prose (UI copy, docs, comments, commit messages) is **ASD-STE100 Simplified Technical English**:

- One topic per sentence: at most 20 words in an instruction, 25 in a description.
- Active voice, present tense. An instruction is a command ("Click Apply"), not a suggestion ("you may want to click Apply").
- Simple words with one meaning: "use", not "utilize"; "start", not "initiate". One thing keeps one word everywhere; grep before you name it.
- Keep the articles. No idioms, slang or contractions in UI copy and docs.

### Text the user reads

UI copy, tooltips, `docs/USER_GUIDE.md` and the tour (`widgets/tutorial_steps.py`) are for a photographer who does not know darkroom terms.

- Say what a control does in plain words first, the darkroom name second ("Print Density: how light or dark the print is, like the exposure time under an enlarger"). Internals (normalization, matrices, log densities, cache keys) belong in `docs/PIPELINE.md`.
- Budgets, each enforced by a test; over budget means cut, not reformat:
  - a tooltip is one sentence of at most 25 words, with no ranges (`tests/test_tooltip_budget.py`); the detail goes in the guide;
  - a guide panel stays under 350 words (`tests/test_section_help_dialog.py`): one sentence on what the card is for, then one bullet per control, and fine-tune controls in one fold may share a bullet;
  - a tour step stays under 40 words (`tests/test_tutorial_overlay.py`).
- Bold only the control name a bullet defines. Edge cases and rare states stay out of the guide unless a user acts on them.
- A label is a noun or a short verb phrase, never a sentence. A message says what happened, then what to do.
- No machine-sounding prose. Use a period, colon or comma, never an em-dash aside (`tests/test_ui_copy.py`). No "not X, but Y", no lists of three for rhythm, no filler adjectives ("seamless", "powerful", "robust"), no closing summary.

### Code comments and developer docs

- **Comments minimal.** Comment only non-obvious constraints the code cannot express (a cache contract, an ordering requirement, a rejected-alternative trap). Never narrate the next line, restate the diff or justify a change to a reviewer. One dense line beats a paragraph; docstrings short and factual.
- **Write the state, not the change.** Code, comments and docs describe how the thing works now. Never "used to", "no longer" or a war story about the bug: the symptom belongs in the commit message, and only there. Write a constraint that exists *because* of a past bug as the rule ("detection runs once, upstream of both engines"), not as its history.
- **No measurements in comments or docs.** No timings, frame rates, file sizes, speedups, error deltas or sample counts from a test run ("113→31 ms", "2.7% further right", "one 35mm night scan"): they are true of one machine and one file, and rot silently. State the constraint instead ("this scan is cached because it is the slowest step in a preview"). Numbers belong in the commit message, a test assertion or a report. Exceptions: a value the code depends on (a threshold, a limit, a unit) and a documented control range.
- **Budget the prose.** An inline comment is 1 or 2 lines, a docstring 1 to 4. A stage change gets at most a short paragraph in `docs/PIPELINE.md`, which keeps the math, mirrored constants and ordering rules and leaves UI behavior to the guide. Over budget means the point is buried: cut, do not reformat. Skip emphasis and rhetoric (bold, "on purpose", "this is not an optimization", em-dash asides, punchlines).
- **Say it once.** A paragraph that states one constraint three ways buries it. A constraint shared by a function and its caller goes in the function that enforces it; the caller says nothing.
- **No notes to a reviewer.** A comment asking someone to confirm, verify or check something is stale the day it merges, and outlives the answer. Open questions and things still to test go in the PR description. `TODO` is for work the code needs, not a message to a person.
- **End on the constraint.** The last sentence of a comment, a docstring or a doc paragraph is a fact, not a conclusion about it ("the one question the pipeline cannot answer about itself", "this is what Esc is for").
