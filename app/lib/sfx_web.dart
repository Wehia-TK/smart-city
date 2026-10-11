import 'dart:js_interop';

@JS('sfxPlay')
external void _play(JSString name);

@JS('sfxDevice')
external void _device(JSString key, JSAny value);

@JS('sfxMuted')
external JSBoolean _muted();

@JS('sfxSetMuted')
external void _setMuted(JSBoolean muted);

// Sounds are decoration: if sfx.js failed to load, carry on silently.

/// Plays a named sound from web/sfx.js.
void sfx(String name) {
  try {
    _play(name.toJS);
  } catch (_) {}
}

/// Plays the sound for an apartment device changing state.
void sfxDevice(String key, Object value) {
  try {
    _device(key.toJS, value is bool ? value.toJS : (value as num).toJS);
  } catch (_) {}
}

bool sfxMuted() {
  try {
    return _muted().toDart;
  } catch (_) {
    return true;
  }
}

void sfxSetMuted(bool muted) {
  try {
    _setMuted(muted.toJS);
  } catch (_) {}
}
