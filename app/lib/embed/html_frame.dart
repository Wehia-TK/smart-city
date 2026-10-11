// Embeds one of the pages in web/ (3D scenes, gate scanner) and exchanges
// postMessage events with it. Web only; other platforms get a placeholder.
export 'html_frame_stub.dart' if (dart.library.js_interop) 'html_frame_web.dart';
