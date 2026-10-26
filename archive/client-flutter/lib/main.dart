import 'package:flutter/cupertino.dart';
import 'features/scanner/scanner_screen.dart';
import 'features/cellar/cellar_screen.dart';
import 'features/history/history_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const WineLMApp());
}

class WineLMApp extends StatelessWidget {
  const WineLMApp({super.key});

  @override
  Widget build(BuildContext context) {
    return const CupertinoApp(
      title: 'WineLM',
      debugShowCheckedModeBanner: false,
      theme: CupertinoThemeData(
        primaryColor: Color(0xFF881337), // Burgundy
        scaffoldBackgroundColor: Color(0xFFF9F7F5),
        barBackgroundColor: Color(0xFFFAF7F5),
        textTheme: CupertinoTextThemeData(
          primaryColor: Color(0xFF1C1917),
        ),
      ),
      home: MainTabScaffold(),
    );
  }
}

class MainTabScaffold extends StatelessWidget {
  const MainTabScaffold({super.key});

  @override
  Widget build(BuildContext context) {
    return CupertinoTabScaffold(
      tabBar: CupertinoTabBar(
        activeColor: const Color(0xFF881337),
        inactiveColor: CupertinoColors.systemGrey,
        items: const [
          BottomNavigationBarItem(
            icon: Icon(CupertinoIcons.camera),
            activeIcon: Icon(CupertinoIcons.camera_fill),
            label: 'Scanner',
          ),
          BottomNavigationBarItem(
            icon: Icon(CupertinoIcons.archivebox),
            activeIcon: Icon(CupertinoIcons.archivebox_fill),
            label: 'My Cellar',
          ),
          BottomNavigationBarItem(
            icon: Icon(CupertinoIcons.time),
            activeIcon: Icon(CupertinoIcons.time_solid),
            label: 'History',
          ),
        ],
      ),
      tabBuilder: (context, index) {
        switch (index) {
          case 0:
            return const ScannerScreen();
          case 1:
            return const CellarScreen();
          case 2:
            return const HistoryScreen();
          default:
            return const ScannerScreen();
        }
      },
    );
  }
}
