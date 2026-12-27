# PC Display V3

Keep the 830-point breadboard, 1/8-inch plastic plate and R4 together. From the front, the USB cable exits on your right. The three screens and the side with the breadboard holes face the same way. The attached Uno faces back. The 8° angle in Assembly.step illustrates a possible installed position with the Uno facing slightly upward. The case itself has parallel faces and no desk bracket.

## Before the full print

1. Print the first two pages of Fit and assembly.pdf on US Letter paper in landscape at 100%. Check the 50 mm mark. Compare your board, plate and cable with page 2. The USB end must clear the side supports, including anything plugged into the R4 headers. If your board is shorter than the pocket, use insulating shims against the plastic to prevent sliding. Do not press on solder joints.
2. Use the small 00 STL or P1S fit test project to try all three displays unpowered. Check centering, connector clearance and washer overlap. The 38.8 mm recess clears the published 38.1 ± 0.1 mm panel outline. Smaller modules need equal thin nonconductive shims around the rim if they can shift. The seat is 2.2 mm deep above the masking lip. Confirm the washers touch only a clear PCB edge.
3. Print only 01 and 02 for the finished housing, or use P1S - Housing.3mf. Open the project in Bambu Studio and confirm the plate, printer and material settings before slicing for your machine. Both STL files already sit on the build surface. See PDF page 3 for hardware and assembly. The 00 test piece is a sample of one pocket, never installed in the enclosure.
4. Allow a cable bend on the right and access to the four screws at the rear. Check jumper height and ventilation. Verify that all three displays run reliably with the case open before closing it. If feeding them from the Uno's 3.3 V pin, check their combined current against the board's available 3.3 V supply.

## Design basis

The 830-point breadboard, attached R4 and 1/8-inch plastic spacer remain the reference stack. The left wall is closed and the right USB-C exit stays in place. The exact shape of the plastic plate, the placement of the R4 and the display breakout geometry are modeled assumptions. Assembly.step contains simplified electronics and screw heads. Case only.step contains the two printable solids.

- [Arduino UNO R4 mechanical dimensions](https://docs.arduino.cc/tutorials/uno-r4-minima/shield-guide/) for the 68.58 × 53.34 mm PCB.
- [Full-size breadboard](https://handsontec.com/dataspecs/accessory/Breadboard-Full.pdf) and [alternate 830-point board](https://docs.rs-online.com/26ed/A700000011097581.pdf) for a range of nominal sizes. The pocket allows 172 × 58 mm.
- [GC9A01 panel drawing, page 5](https://www.lcdwiki.com/res/MSP1281/TFT1281-SPEC_V1.0.pdf) and [seven-pin display reference](https://protosupplies.com/product/ips-lcd-128-round-pcb-gc9a01/) for a 32.4 mm active area and nominal 38 × 45.5 mm breakout. The window masks 0.3 mm of the active radius to help hide the rim.
- [Arduino UNO R4 Minima data sheet](https://docs.arduino.cc/resources/datasheets/ABX00080-datasheet.pdf) for the power architecture.

The checks cover all three screen seats, the viewing apertures, retaining washer contact, cover removal over the USB plug, STEP readback, STL mesh integrity and Bambu Studio slicing. Physical dimensions and electrical load on the actual setup remain unmeasured.

## Editable files

The STEP files are solid CAD. The DXF contains full-size reference outlines in millimetres. It is a layout drawing, not cutting instructions. For scripted changes run case_v2.py using Python with cadquery-ocp 7.9. This regenerates the STEP and STL files and the preview meshes. Run preview.py in Blender 5.2 for the illustrations and drawings.py with ReportLab and ezdxf for the PDF and DXF. These scripts use Windows fonts. Update drawing labels and re-slice after dimensional changes.
