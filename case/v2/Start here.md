# PC Display V2

Keep the 830-point breadboard, 1/8-inch plastic plate and R4 together. From the front, the USB cable exits on your right. The three screens and the side with the breadboard holes face the same way. The attached Uno faces back. The 8° angle in Assembly.step illustrates a possible installed position with the Uno facing slightly upward. The case itself has parallel faces and no desk bracket.

## Before the full print

1. Print the first two pages of Fit and assembly.pdf on US Letter paper in landscape at 100%. Check the 50 mm mark. Compare your board, plate and cable with page 2. The USB end must clear the side supports, including anything plugged into the R4 headers. If your board is shorter than the pocket, use insulating shims against the plastic to prevent sliding. Do not press on solder joints.
2. Try the small 00 STL or P1S fit test project with one unpowered display. Check glass centering, connector clearance, screw fit and washer overlap. The screen should settle into the pocket freely. A nominal 35.6 mm round body has 0.35 mm clearance per side. The glass seat is 2.2 mm deep above the masking lip. A different module or flex cable may need an adjusted seat. Do not scale the whole case to fit one part.
3. Print only 01 and 02 for the finished housing, or use P1S - Housing.3mf. Open the project in Bambu Studio and confirm the plate, printer and material settings before slicing for your machine. Both STL files already sit on the build surface. See PDF page 3 for hardware and assembly. The 00 test piece is a sample of one pocket, never installed in the enclosure.
4. Allow a cable bend on the right, room for the HW-131 lead on the left and access to the four screws at the rear. Check the actual jumper height and keep the vents unobstructed. Leave a supply that overheats disconnected.

## Design basis

The inventory lists 830-point breadboards and an HW-131 but does not specify the breadboard manufacturer or the display breakout revision. The shape of the plastic plate, placement of the R4 at the right end, opposite placement of the HW-131, connector envelopes and screen board are modeled assumptions. The electronic parts and screw heads in Assembly.step are simplified reference solids. The loose wiring is omitted. The two printable solids are in Case only.step.

- [Arduino UNO R4 mechanical dimensions](https://docs.arduino.cc/tutorials/uno-r4-minima/shield-guide/) for the 68.58 × 53.34 mm PCB.
- [Full-size breadboard](https://handsontec.com/dataspecs/accessory/Breadboard-Full.pdf) and [alternate 830-point board](https://docs.rs-online.com/26ed/A700000011097581.pdf) for a range of nominal sizes. The pocket allows 172 × 58 mm.
- [GC9A01 panel drawing, page 5](https://www.lcdwiki.com/res/MSP1281/TFT1281-SPEC_V1.0.pdf) and [seven-pin display reference](https://protosupplies.com/product/ips-lcd-128-round-pcb-gc9a01/) for a 32.4 mm active area and nominal 38 × 45.5 mm breakout. The window masks 0.3 mm of the active radius to help hide the rim.
- [HW-131 module reference](https://sun-light.com.sg/index.php?product_id=4373&route=product%2Fproduct) for a 53 × 32 mm board.

The checks cover CAD intersections against the housing, STEP readback, STL mesh integrity and Bambu Studio slicing. No physical test print or hardware fit has been observed.

## Editable files

The STEP files are solid CAD. The DXF contains full-size reference outlines in millimetres. It is a layout drawing, not cutting instructions. For scripted changes run case_v2.py using Python with cadquery-ocp 7.9. This regenerates the STEP and STL files and the preview meshes. Run preview.py in Blender 5.2 for the illustrations and drawings.py with ReportLab and ezdxf for the PDF and DXF. These scripts use Windows fonts. Update drawing labels and re-slice after dimensional changes.
