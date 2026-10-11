// Decodes QR frames off the main thread. The scanner and the 3D gate map share one browser
// thread, so decoding there (100+ ms per frame) made the 3D view stutter.
importScripts('../vendor/jsQR.js');
self.onmessage = e => {
  const { data, width, height } = e.data;
  const code = jsQR(new Uint8ClampedArray(data), width, height, { inversionAttempts: 'dontInvert' });
  self.postMessage(code && code.data ? code.data : null);
};
