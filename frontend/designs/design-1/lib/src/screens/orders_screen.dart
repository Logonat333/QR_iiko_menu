import 'package:flutter/material.dart';
import '../state/app_state.dart';
import '../models/cart_item.dart';
import '../theme.dart';

class OrdersScreen extends StatefulWidget {
  const OrdersScreen({super.key, this.withAppBar = true});

  /// When used inside a tab, set to false to avoid nested AppBars.
  final bool withAppBar;

  @override
  State<OrdersScreen> createState() => _OrdersScreenState();
}

class _OrdersScreenState extends State<OrdersScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      AppScope.of(context).fetchOrders();
    });
  }

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    Widget body() => AnimatedBuilder(
          animation: app,
          builder: (context, _) {
            return RefreshIndicator(
              onRefresh: app.fetchOrders,
              child: ListView.separated(
                padding: const EdgeInsets.all(16),
                itemCount: app.orders.length,
                separatorBuilder: (_, __) => const SizedBox(height: 12),
                itemBuilder: (context, i) {
                  final o = app.orders[i];
                  return Card(
                    child: Padding(
                      padding: const EdgeInsets.all(12),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(o.id, style: const TextStyle(fontWeight: FontWeight.w600)),
                          if (o.sum != null)
                            Text('Сумма: ${o.sum!.toStringAsFixed(2)} ₽',
                                style: const TextStyle(color: Colors.black54)),
                          const SizedBox(height: 8),
                          Row(
                            children: [
                              Expanded(
                                child: OutlinedButton(
                                  onPressed: () => _openAddMore(context, app, o.id),
                                  child: const Text('Дозаказать'),
                                ),
                              ),
                              const SizedBox(width: 8),
                              Expanded(
                                child: FilledButton(
                                  onPressed: () => _openPay(context, app, o.id),
                                  child: const Text('Оплатить'),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                  );
                },
              ),
            );
          },
        );

    if (widget.withAppBar) {
      return Scaffold(appBar: AppBar(title: const Text('Мои заказы')), body: body());
    }
    return body();
  }

  Future<void> _openPay(BuildContext context, AppState app, String orderId) async {
    final required = await app.fetchOrderTotal(orderId);
    final sumCtrl = TextEditingController(text: required.toStringAsFixed(2));
    String kind = 'Cash';
    String email = '';
    await showModalBottomSheet(
      context: context,
      shape: roundedSheetShape(),
      isScrollControlled: true,
      builder: (_) => Padding(
        padding: EdgeInsets.only(
          bottom: MediaQuery.of(context).viewInsets.bottom + 16,
          left: 16,
          right: 16,
          top: 16,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Оплата заказа', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 12),
            TextField(controller: sumCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Сумма')),
            const SizedBox(height: 8),
            DropdownButtonFormField<String>(
              value: kind,
              items: const [
                DropdownMenuItem(value: 'Cash', child: Text('Наличные')),
                DropdownMenuItem(value: 'Card', child: Text('Карта')),
                DropdownMenuItem(value: 'External', child: Text('Внешний')),
              ],
              onChanged: (v) => kind = v ?? kind,
              decoration: const InputDecoration(labelText: 'Способ'),
            ),
            const SizedBox(height: 8),
            TextField(onChanged: (v) => email = v, decoration: const InputDecoration(labelText: 'Email чека')), 
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: FilledButton(
                    onPressed: () async {
                      final sum = double.tryParse(sumCtrl.text.replaceAll(',', '.')) ?? 0;
                      if (sum < required) {
                        if (context.mounted) {
                          ScaffoldMessenger.of(context).showSnackBar(
                            SnackBar(content: Text('Сумма меньше требуемой (≥ ${required.toStringAsFixed(2)} ₽)')),
                          );
                        }
                        return;
                      }
                      await app.payOrder(orderId, sum: sum, kind: kind);
                      await app.closeOrder(orderId, needReceipt: true, email: email.isEmpty ? null : email);
                      if (context.mounted) Navigator.pop(context);
                      await app.fetchOrders();
                      if (context.mounted) {
                        ScaffoldMessenger.of(context).showSnackBar(
                          const SnackBar(content: Text('Заказ оплачен и закрыт')),
                        );
                      }
                    },
                    child: const Text('ОПЛАТИТЬ'),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _openAddMore(BuildContext context, AppState app, String orderId) async {
    final selections = <String, int>{};
    await showModalBottomSheet(
      context: context,
      shape: roundedSheetShape(),
      isScrollControlled: true,
      builder: (_) => StatefulBuilder(
        builder: (context, setState) {
          double total = 0;
          selections.forEach((pid, amt) {
            final p = app.products.firstWhere((e) => e.id == pid, orElse: () => throw Exception('not found'));
            total += p.price * amt;
          });
          return Padding(
            padding: EdgeInsets.only(
              bottom: MediaQuery.of(context).viewInsets.bottom + 16,
              left: 16,
              right: 16,
              top: 16,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text('Добавить к заказу', style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: 8),
                Flexible(
                  child: ListView.builder(
                    shrinkWrap: true,
                    itemCount: app.products.length,
                    itemBuilder: (context, i) {
                      final p = app.products[i];
                      final amt = selections[p.id] ?? 0;
                      return ListTile(
                        title: Text(p.name),
                        subtitle: Text('${p.price.toStringAsFixed(2)} ₽'),
                        trailing: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            IconButton(
                              icon: const Icon(Icons.remove_circle_outline),
                              onPressed: () => setState(() {
                                final v = (selections[p.id] ?? 0) - 1;
                                if (v > 0) selections[p.id] = v; else selections.remove(p.id);
                              }),
                            ),
                            Text('$amt'),
                            IconButton(
                              icon: const Icon(Icons.add_circle_outline),
                              onPressed: () => setState(() {
                                selections[p.id] = (selections[p.id] ?? 0) + 1;
                              }),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(child: Text('Итого: ${total.toStringAsFixed(2)} ₽', style: const TextStyle(fontWeight: FontWeight.w600))),
                    FilledButton(
                      onPressed: selections.isEmpty
                          ? null
                          : () async {
                              final items = selections.entries
                                  .map((e) => CartItem(productId: e.key, name: '', price: 0, amount: e.value))
                                  .toList();
                              await app.addItemsToOrder(orderId, items);
                              if (context.mounted) Navigator.pop(context);
                              await app.fetchOrders();
                              if (context.mounted) {
                                ScaffoldMessenger.of(context).showSnackBar(
                                  const SnackBar(content: Text('Дозаказ отправлен')),
                                );
                              }
                            },
                      child: const Text('ДОБАВИТЬ'),
                    ),
                  ],
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}
