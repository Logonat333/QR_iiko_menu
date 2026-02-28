import 'package:flutter/material.dart';
import '../state/app_state.dart';
import '../theme.dart';
import 'tabs/home_screen.dart';
import 'tabs/menu_screen.dart';
import 'tabs/cart_screen.dart';
import 'tabs/account_screen.dart';
import '../screens/orders_screen.dart';

class RootShell extends StatefulWidget {
  const RootShell({super.key});

  @override
  State<RootShell> createState() => _RootShellState();
}

class _RootShellState extends State<RootShell> {
  int index = 0; // 0: home, 1: menu, 2: cart, 3: orders

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    final pages = [
      const HomeScreen(),
      const MenuScreen(),
      const CartScreen(),
      const OrdersScreen(withAppBar: false),
    ];
    return AnimatedBuilder(
      animation: app,
      builder: (context, _) {
        final titles = [
          'TABLE: ${app.table}',
          'Menu',
          'Cart',
          'Orders',
        ];
        return Scaffold(
          appBar: AppBar(
            title: Text(titles[index]),
            actions: [
              IconButton(
                icon: const Icon(Icons.person_outline),
                onPressed: () => Navigator.of(context).push(
                  MaterialPageRoute(builder: (_) => const AccountScreen()),
                ),
                tooltip: 'Профиль',
              )
            ],
          ),
          body: pages[index],
          bottomNavigationBar: NavigationBar(
            selectedIndex: index,
            onDestinationSelected: (i) async {
              if (i == 3) {
                await app.fetchOrders();
              }
              setState(() => index = i);
            },
            destinations: [
              const NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: ''),
              const NavigationDestination(icon: Icon(Icons.grid_view_outlined), selectedIcon: Icon(Icons.grid_view), label: ''),
              _cartDestination(app),
              _ordersDestination(app),
            ],
          ),
          floatingActionButton: index == 2 && app.cart.isNotEmpty
              ? FloatingActionButton.extended(
                  onPressed: () async {
                    try {
                      final id = await app.createOrder();
                      await app.fetchOrders();
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(content: Text('Заказ создан: $id')),
                      );
                      // Опционально переходим в список заказов
                      // ignore: use_build_context_synchronously
                      // Navigator.of(context).push(MaterialPageRoute(builder: (_) => const OrdersScreen()));
                    } catch (e) {
                      if (!context.mounted) return;
                      ScaffoldMessenger.of(context).showSnackBar(
                        SnackBar(content: Text('Ошибка: $e')),
                      );
                    }
                  },
                  icon: const Icon(Icons.check_circle_outline),
                  label: Text('Итого ${app.cartTotal.toStringAsFixed(2)} ₽'),
                )
              : null,
        );
      },
    );
  }
}

NavigationDestination _cartDestination(AppState app) {
  final count = app.cart.fold<int>(0, (s, i) => s + i.amount);
  Widget withBadge(Widget icon) => Badge(
        isLabelVisible: count > 0,
        backgroundColor: Colors.red,
        label: Text('$count'),
        child: icon,
      );
  return NavigationDestination(
    icon: withBadge(const Icon(Icons.shopping_cart_outlined)),
    selectedIcon: withBadge(const Icon(Icons.shopping_cart)),
    label: '',
  );
}

NavigationDestination _ordersDestination(AppState app) {
  final count = app.activeOrdersCount;
  Widget withBadge(Widget icon) => Badge(
        isLabelVisible: count > 0,
        backgroundColor: Colors.red,
        label: Text('$count'),
        child: icon,
      );
  return NavigationDestination(
    icon: withBadge(const Icon(Icons.receipt_long_outlined)),
    selectedIcon: withBadge(const Icon(Icons.receipt_long)),
    label: '',
  );
}
