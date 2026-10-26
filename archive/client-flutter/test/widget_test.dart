import 'package:flutter_test/flutter_test.dart';
import 'package:winery_vlm_client/main.dart';

void main() {
  testWidgets('WineLMApp smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const WineLMApp());
    expect(find.text('Scanner'), findsOneWidget);
    expect(find.text('My Cellar'), findsOneWidget);
    expect(find.text('History'), findsOneWidget);
  });
}
