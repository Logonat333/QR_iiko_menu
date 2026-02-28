import 'package:flutter/material.dart';
import 'theme.dart';
import 'state/app_state.dart';
import 'screens/root_shell.dart';

class IikoApp extends StatefulWidget {
  const IikoApp({super.key});

  @override
  State<IikoApp> createState() => _IikoAppState();
}

class _IikoAppState extends State<IikoApp> {
  final AppState app = AppState();

  @override
  void initState() {
    super.initState();
    // Preload data when app starts
    app.loadInitial();
  }

  @override
  void dispose() {
    app.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AppScope(
      app: app,
      child: MaterialApp(
        title: 'iiko Front',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(),
        home: const RootShell(),
      ),
    );
  }
}

