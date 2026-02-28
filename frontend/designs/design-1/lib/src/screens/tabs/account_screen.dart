import 'package:flutter/material.dart';
import '../../state/app_state.dart';
import '../orders_screen.dart';

class AccountScreen extends StatelessWidget {
  const AccountScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return AnimatedBuilder(
        animation: app,
        builder: (context, _) {
          return Scaffold(
            appBar: AppBar(
              title: const Text('Profile'),
              // Back arrow appears automatically on pushed routes
            ),
            body: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                const SizedBox(height: 12),
                const CircleAvatar(radius: 36, child: Icon(Icons.person, size: 36)),
                const SizedBox(height: 12),
                Center(
                  child: Text('Lorem ipsum', style: Theme.of(context).textTheme.titleMedium),
                ),
                Center(
                  child: Text('lorem.ipsum@domain.com', style: TextStyle(color: Colors.grey.shade600)),
                ),
                const SizedBox(height: 24),
                Card(
                  child: Column(
                    children: [
                      ListTile(
                        title: const Text('Мои заказы'),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => Navigator.of(context).push(
                          MaterialPageRoute(builder: (_) => const OrdersScreen()),
                        ),
                      ),
                      const Divider(height: 0),
                      ListTile(
                        title: const Text('Настройки (API & стол)'),
                        subtitle: Text('API: ${app.apiBase}  |  Стол: ${app.table}'),
                        trailing: const Icon(Icons.tune_outlined),
                        onTap: () async {
                          await showDialog<void>(
                            context: context,
                            builder: (_) => _ApiConfigDialog(app: app),
                          );
                        },
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 24),
                FilledButton.tonal(
                  onPressed: () {},
                  child: const Text('LOG OUT'),
                )
              ],
            ),
          );
        });
  }
}

class _ApiConfigDialog extends StatefulWidget {
  const _ApiConfigDialog({required this.app});
  final AppState app;

  @override
  State<_ApiConfigDialog> createState() => _ApiConfigDialogState();
}

class _ApiConfigDialogState extends State<_ApiConfigDialog> {
  late final TextEditingController apiCtrl;
  late final TextEditingController tableCtrl;

  @override
  void initState() {
    super.initState();
    apiCtrl = TextEditingController(text: widget.app.apiBase);
    tableCtrl = TextEditingController(text: widget.app.table);
  }

  @override
  void dispose() {
    apiCtrl.dispose();
    tableCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Конфигурация'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          TextField(controller: apiCtrl, decoration: const InputDecoration(labelText: 'API Base (например http://localhost:8000)')),
          const SizedBox(height: 12),
          TextField(controller: tableCtrl, decoration: const InputDecoration(labelText: 'Стол (table)')),
        ],
      ),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: const Text('Отмена')),
        FilledButton(
          onPressed: () async {
            await widget.app.setApiAndTable(apiBaseUrl: apiCtrl.text.trim(), tableId: tableCtrl.text.trim());
            if (context.mounted) Navigator.pop(context);
          },
          child: const Text('СОХРАНИТЬ'),
        ),
      ],
    );
  }
}
