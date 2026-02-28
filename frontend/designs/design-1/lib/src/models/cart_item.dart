class CartItem {
  final String productId;
  final String name;
  final double price;
  int amount;

  CartItem({
    required this.productId,
    required this.name,
    required this.price,
    this.amount = 1,
  });

  double get line => price * amount;

  Map<String, dynamic> toOrderJson() => {
        'productId': productId,
        'amount': amount,
      };
}

