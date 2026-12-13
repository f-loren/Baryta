# Baryta Guide

Baryta turns scans of film negatives into finished prints. The work follows the darkroom: import a roll, look at the contact sheet, develop the photos you keep, export them.

## Import a roll

Click **Import…** at the top left. Choose where the scans come from:

- **From a Folder**: choose the folder that holds the scans of one roll. **Capture** tells what you scanned with, and **Light** the light behind the negative. Auto reads them from each file.
- **From a Scanner**: scan now with a film scanner. The scanner, the film and the quality settings come from the last roll.
- **From a Scanlight**: scan now with a camera over a Scanlight or a light box.

Click **Import**. Baryta converts every photo and opens the roll on the contact sheet. A roll you imported before opens with its kept and rejected photos.

## The contact sheet

The roll shows as positives. Click a photo to select it. Shift-click or Command-click adds photos, as in the Finder.

- **Keep** (P) and **Reject** (X) mark the selected photos. A rejected photo stays out of Develop and Export.
- **All Photos**, **Kept** and **Rejected** show a part of the roll.
- **Negative** shows the scans as they came from the scanner. Hold N to see them for a moment.
- **Paste** prints the selected photos like the photo you copied in Develop.
- **Develop** opens the selected photos one at a time. Enter or a double-click does the same.

## Develop

The photo fills the window. The bar under it asks one question at a time:

- **Framing**: the shape of the print and the crop.
- **Density**: how light or dark the print is. Click the band of the test strip you like.
- **Contrast**: how hard the print is, from grade 0 to grade 4. Click a band again.
- **Color**: move the point in the square toward the color the print needs: yellow or blue across, magenta or green up and down.
- **Paper**: the paper the photo prints on. Each band shows one paper.
- **Cleanup**: remove dust automatically, or click each speck.
- **Dodging**: draw an area on the photo and make it lighter or darker.

**Next** goes to the next question, and from the last one to the next photo. The arrow keys move between the photos of the selection. **Before / After** shows the photo before your changes. Hold N to see the negative.

**Copy** takes the settings of the photo. **Paste** puts them on another photo: density, contrast and color add to that photo's own neutral, so each frame keeps its exposure. **Like Previous** prints the photo like the one before it.

## Export

Click **Export…**. Choose the photos (**Developed**, **This Photo** or **Whole Roll**), the format, the long edge and the folder. Each photo goes out with its own print. Rejected photos never go out.

## The ⋯ menu and Find

The ⋯ menu at the top right holds the rare commands: Roll Settings (film stock, camera and lens), Contact Sheet, the Laboratory, Preferences, updates and About.

Press Command-K to find any command or Laboratory card by name.

**Report an Issue…** saves a file with the version, your system and the log, then opens a bug form on GitHub. Drag the file into the form, with a screenshot if you want one. An error message has the same button.

If Baryta takes no click or key during a start, the next start runs without the graphics card and opens this form. **Use the Graphics Card Again** in the ⋯ menu turns the graphics card back on from the next start.

## The Laboratory

The Laboratory opens at the right. It holds every engine setting, also the ones Baryta does not show in Develop. A change there applies to the open photo, as in Develop. Click ⓘ on a card to read about its controls.

## Preferences

- **Appearance**: Night or Day. The change applies when Baryta starts again.
- **Install Updates Automatically**: Baryta downloads a new version in the background and installs it when you close it.
- **Customize Shortcuts…**: change the key of each action, Keep and Reject included.
