import 'package:flutter/material.dart';

/// One bar, made of stacked segments (bottom to top).
class Bar {
  const Bar(this.label, this.segments, {this.highlight = false, this.caption});
  final String label;
  final List<double> segments;
  final bool highlight;
  final String? caption;     // shown above the bar
  double get total => segments.fold(0, (a, b) => a + b);
}

/// Simple stacked bar chart drawn with plain widgets (no chart dependency).
class BarChart extends StatelessWidget {
  const BarChart({super.key, required this.bars, required this.colors, this.height = 160, this.legend, this.labelEvery = 1});
  final List<Bar> bars;
  final List<Color> colors;          // one per segment
  final double height;
  final List<String>? legend;        // one per segment
  final int labelEvery;              // show every Nth x label (for dense charts)

  @override
  Widget build(BuildContext context) {
    final maxV = bars.fold<double>(0, (m, b) => b.total > m ? b.total : m);
    final scale = maxV <= 0 ? 0.0 : 1 / maxV;
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      SizedBox(
        height: height,
        child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          for (final b in bars)
            Expanded(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 2),
                child: Column(mainAxisAlignment: MainAxisAlignment.end, children: [
                  if (b.caption != null)
                    Text(b.caption!, maxLines: 1, overflow: TextOverflow.clip,
                        style: TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: b.highlight ? colors.first : const Color(0xFF667085))),
                  const SizedBox(height: 2),
                  Flexible(
                    child: FractionallySizedBox(
                      heightFactor: (b.total * scale).clamp(0.0, 1.0),
                      child: ClipRRect(
                        borderRadius: const BorderRadius.vertical(top: Radius.circular(4)),
                        child: Column(verticalDirection: VerticalDirection.up, children: [
                          for (var i = 0; i < b.segments.length; i++)
                            if (b.segments[i] > 0)
                              Expanded(
                                flex: (b.segments[i] * 1000).round().clamp(1, 1 << 30),
                                child: Container(
                                  color: colors[i % colors.length].withValues(alpha: b.highlight || bars.every((x) => !x.highlight) ? 1 : 0.55),
                                ),
                              ),
                        ]),
                      ),
                    ),
                  ),
                ]),
              ),
            ),
        ]),
      ),
      const SizedBox(height: 4),
      Row(children: [
        for (var i = 0; i < bars.length; i++)
          Expanded(
            child: Text(i % labelEvery == 0 ? bars[i].label : '',
                textAlign: TextAlign.center, maxLines: 1, overflow: TextOverflow.visible,
                style: TextStyle(fontSize: 10, color: bars[i].highlight ? const Color(0xFF0F172A) : const Color(0xFF667085),
                    fontWeight: bars[i].highlight ? FontWeight.w700 : FontWeight.w400)),
          ),
      ]),
      if (legend != null) ...[
        const SizedBox(height: 8),
        Wrap(spacing: 14, runSpacing: 4, children: [
          for (var i = 0; i < legend!.length; i++)
            Row(mainAxisSize: MainAxisSize.min, children: [
              Container(width: 10, height: 10, decoration: BoxDecoration(color: colors[i % colors.length], borderRadius: BorderRadius.circular(3))),
              const SizedBox(width: 5),
              Text(legend![i], style: const TextStyle(fontSize: 11, color: Color(0xFF475467))),
            ]),
        ]),
      ],
    ]);
  }
}
