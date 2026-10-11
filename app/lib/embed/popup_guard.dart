import 'package:flutter/widgets.dart';

/// Number of popup routes (dialogs, bottom sheets, menus) currently open.
///
/// On the web, embedded pages (3D views, QR scanner) are iframes that sit above Flutter's
/// canvas for pointer events: a dialog drawn over one looks on top, but taps in that area
/// go to the iframe. HtmlFrame listens to this and stops taking pointer events while any
/// popup is open, so dialog buttons over a 3D view work.
final ValueNotifier<int> openPopups = ValueNotifier(0);

class PopupGuard extends NavigatorObserver {
  @override
  void didPush(Route route, Route? previousRoute) {
    if (route is PopupRoute) openPopups.value++;
  }

  @override
  void didPop(Route route, Route? previousRoute) => _closed(route);

  @override
  void didRemove(Route route, Route? previousRoute) => _closed(route);

  void _closed(Route route) {
    if (route is PopupRoute && openPopups.value > 0) openPopups.value--;
  }
}
