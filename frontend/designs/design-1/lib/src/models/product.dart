class Product {
  final String id;
  final String name;
  final double price;
  final String? imageUrl;

  Product({
    required this.id,
    required this.name,
    required this.price,
    this.imageUrl,
  });

  factory Product.fromJson(Map<String, dynamic> j) => Product(
        id: (j['id'] ?? j['productId'] ?? '').toString(),
        name: (j['name'] ?? '—').toString(),
        price: ((j['price'] ?? 0) as num).toDouble(),
        imageUrl: j['image']?.toString(),
      );
}

