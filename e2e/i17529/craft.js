// craft.js broken|split: write a pasteboard that makes the macOS sender send RGBA and PNG that differ.
//   broken: one item, public.tiff 3x3 + public.png that is not a PNG
//   split:  item 1 public.tiff 5x5, item 2 public.png 2x2
ObjC.import("AppKit");
function rep(w) {
  return $.NSBitmapImageRep.alloc.initWithBitmapDataPlanesPixelsWidePixelsHighBitsPerSampleSamplesPerPixelHasAlphaIsPlanarColorSpaceNameBytesPerRowBitsPerPixel(null, w, w, 8, 4, true, false, "NSDeviceRGBColorSpace", w * 4, 32);
}
function png(w) { return rep(w).representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $({})); }
function run(argv) {
  var pb = $.NSPasteboard.generalPasteboard, items = [];
  if (argv[0] === "broken") {
    var it = $.NSPasteboardItem.alloc.init;
    it.setDataForType(rep(3).TIFFRepresentation, "public.tiff");
    it.setDataForType($("this is not a png").dataUsingEncoding($.NSUTF8StringEncoding), "public.png");
    items.push(it);
  } else {
    var a = $.NSPasteboardItem.alloc.init, b = $.NSPasteboardItem.alloc.init;
    a.setDataForType(rep(5).TIFFRepresentation, "public.tiff");
    b.setDataForType(png(2), "public.png");
    items.push(a, b);
  }
  pb.clearContents;
  pb.writeObjects($(items));
  return "wrote " + argv[0];
}
