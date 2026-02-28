import 'package:flutter/material.dart';

// Colors from current web CSS
const _primary = Color(0xFF9678D3); // PANTONE 2655
const _secondary = Color(0xFFCFBC9E); // PANTONE 467

ThemeData buildTheme() {
  final base = ThemeData.light(useMaterial3: true);
  return base.copyWith(
    colorScheme: base.colorScheme.copyWith(
      primary: _primary,
      secondary: _secondary,
      surface: Colors.white,
    ),
    appBarTheme: const AppBarTheme(
      elevation: 0,
      backgroundColor: Colors.white,
      foregroundColor: Colors.black87,
      centerTitle: false,
    ),
    scaffoldBackgroundColor: const Color(0xFFF7F7F9),
    // Flutter 3.24+ expects CardThemeData for ThemeData.cardTheme
    cardTheme: const CardThemeData(
      color: Colors.white,
      elevation: 2,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.all(Radius.circular(16))),
    ),
    inputDecorationTheme: const InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.all(Radius.circular(12))),
      isDense: true,
    ),
  );
}

RoundedRectangleBorder roundedSheetShape() => const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    );
