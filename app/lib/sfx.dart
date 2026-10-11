// Sound effects. The sounds are synthesised in web/sfx.js; native builds stay silent.
export 'sfx_stub.dart' if (dart.library.js_interop) 'sfx_web.dart';
