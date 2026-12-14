This folder holds the STL files needed to make a cartridge for the Fujversal-Atari2600-Rev1 board.

This version has been updated from the original design to provide proper board placement, as well as access to both the SD card and USB port.
Pinhole access is provided to the four push-buttons on the PCB.

A complete cartridge consists of three pieces:
* Front Shell
* PCB Holder
* Rear Shell (Plus light pipe if using 3D printed light pipe insert.)

# File descriptions
* **Atari-2600-Front-Shell.stl** provides the front halve of the cartridge.
* **Atari-2600-PCB-Holder.stl**  provides the PCB holder.
* **Atari-2600-Rear-Shell.stl** provides a rear shell with two rear facing holes for the LEDs. Both holes are designed to be filled with 1.75mm clear filament which is used as a light pipe. (see below)
* **Atari-2600-Rear-Shell-For-Separately-Printed-LightPipe.stl** provides a rear shell with cutout for a light pipe which must be printed separately using clear filament.
  * **Atari-2600-Light-Pipe-to-Print-Separately.stl** provides a light pipe to be printed with clear filament and used with the rear shell listed above. Test show that, for best results, print with at least 2 vertical and 2 horizontal shells with 100% rectilinear infill.
* **Atari-2600-Rear-Shell-and-LightPipe-MultiFilament.3mf** provides a rear shell and light pipe with not gaps in the proper print orientation. This requires a FDM printer capable of multi filament printing.

Step files are provided to facilitate customizations.

# Light Pipe Using 1.75mm Clear Filament
The print file Shell-Atari-2600-Rear-Shell.stl includes two holes close to the top of the cartridge that provide viewing of the two status LEDs. They are designed to be filled with 1.75mm clear filament which is used as a light pipe. Place the case face down on a flat surface. Insert the filament into the hole and cut it so a small amount is left above the surface on the inside. Use a soldering iron at around 250C to melt the filament until it's flush against the case. Demonstration of this process on the Apple II case is available on [Youtube](https://youtu.be/darUmb1zTk4).

Be careful not to cover the third hole, as it is provides access to one of the push-buttons.

# Light Pipe Using Separately Printed Light Pipe
Print the file **Atari-2600-Rear-Shell-For-Separately-Printed-LightPipe.stl** in your choice of color and **Atari-2600-Light-Pipe-to-Print-Separately.stl** in clear filament. Insert the printed light pipe into the socket. Notice that two "wings" extend past the case. Use a soldering iron at around 250C to melt the "wings" until they are flush against the case. This will hold the light pipe in place.

# Assembly
To assemble the case, place the rear shell on a flat surface. Insert the PCB component side down into the PCB holder. The larger gap of the PCB holder should also face down. The four mounting holes on the PCB should settle on the four pegs in the rear shell. Finally, place the rear shell while guiding the other half of the PCB holder.

Use four M3x12 screws to fasten the case together.

![Installing the light pipes](Atari-2600-Filiament-Light-Pipe.jpg)

![Installing the separately printed light pipes](Atari-2600-Separate-Light-Pipe.jpg)

![Installing the PCB holder](Atari-2600-Holder-Installation.jpg)

