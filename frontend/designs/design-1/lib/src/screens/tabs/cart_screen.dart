import 'package:flutter/material.dart';
import '../../state/app_state.dart';

class CartScreen extends StatelessWidget {
  const CartScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final app = AppScope.of(context);
    return AnimatedBuilder(
      animation: app,
      builder: (context, _) {
        if (app.cart.isEmpty) {
          return const Center(child: Text('Корзина пуста'));
        }
        return ListView.separated(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
          itemCount: app.cart.length,
          separatorBuilder: (_, __) => const SizedBox(height: 12),
          itemBuilder: (context, i) {
            final item = app.cart[i];
            return Card(
              child: ListTile(
                title: Text(item.name),
                subtitle: Text('${item.price.toStringAsFixed(2)} ₽ · x${item.amount}'),
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    IconButton(icon: const Icon(Icons.remove), onPressed: () => app.decFromCart(item.productId)),
                    IconButton(icon: const Icon(Icons.add), onPressed: () => app.addToCart(item.productId)),
                    IconButton(icon: const Icon(Icons.delete_outline), onPressed: () => app.removeFromCart(item.productId)),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }
}

