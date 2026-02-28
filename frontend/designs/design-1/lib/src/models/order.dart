class OrderSummary {
  final String id;
  final String? name;
  final double? sum;
  final String? table;

  OrderSummary({required this.id, this.name, this.sum, this.table});

  factory OrderSummary.fromJson(Map<String, dynamic> j) {
    return OrderSummary(
      id: (j['id'] ?? j['orderId'] ?? j['uuid'] ?? '').toString(),
      name: j['name']?.toString(),
      sum: (j['sum'] is num) ? (j['sum'] as num).toDouble() : null,
      table: j['table']?.toString(),
    );
  }
}

