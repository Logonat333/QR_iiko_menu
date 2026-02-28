import 'dart:async';

import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/product.dart';
import '../models/cart_item.dart';
import '../models/order.dart';
import '../services/api_client.dart';

// Configurable via --dart-define
const String kDefaultApi = String.fromEnvironment('API_BASE', defaultValue: 'http://localhost:8000');
const String kDefaultTable = String.fromEnvironment('TABLE', defaultValue: '1');

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState app, required Widget child})
      : super(notifier: app, child: child);

  static AppState of(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;
}

class AppState extends ChangeNotifier {
  late ApiClient api;
  String apiBase = kDefaultApi;
  String table = kDefaultTable;

  String? currentOrderId;
  final Set<String> myOrderIds = <String>{};

  final List<Product> products = [];
  final List<CartItem> cart = [];
  final List<OrderSummary> orders = [];

  double get cartTotal => cart.fold(0.0, (s, i) => s + i.line);

  Future<void> loadInitial() async {
    final prefs = await SharedPreferences.getInstance();
    apiBase = prefs.getString('api') ?? kDefaultApi;
    table = prefs.getString('table') ?? kDefaultTable;
    currentOrderId = prefs.getString('orderId');
    final stored = prefs.getStringList('myOrderIds') ?? const <String>[];
    myOrderIds
      ..clear()
      ..addAll(stored.where((e) => e.trim().isNotEmpty));
    api = ApiClient(apiBase);
    await loadMenu();
  }

  Future<void> setApiAndTable({required String apiBaseUrl, required String tableId}) async {
    final prefs = await SharedPreferences.getInstance();
    apiBase = apiBaseUrl;
    table = tableId;
    await prefs.setString('api', apiBase);
    await prefs.setString('table', table);
    api = ApiClient(apiBase);
    notifyListeners();
  }

  Future<void> loadMenu() async {
    final data = await api.get('/api/menu');
    final list = (data is Map && data['products'] is List)
        ? (data['products'] as List)
        : (data is List ? data : <dynamic>[]);
    products
      ..clear()
      ..addAll(list.map((e) => Product.fromJson(Map<String, dynamic>.from(e))));
    notifyListeners();
  }

  // Cart operations
  void addToCart(String productId) {
    final p = products.firstWhere((e) => e.id == productId, orElse: () => Product(id: productId, name: productId, price: 0));
    final idx = cart.indexWhere((e) => e.productId == productId);
    if (idx >= 0) {
      cart[idx].amount++;
    } else {
      cart.add(CartItem(productId: p.id, name: p.name, price: p.price));
    }
    notifyListeners();
  }

  void decFromCart(String productId) {
    final idx = cart.indexWhere((e) => e.productId == productId);
    if (idx >= 0) {
      final item = cart[idx];
      item.amount--;
      if (item.amount <= 0) cart.removeAt(idx);
      notifyListeners();
    }
  }

  void removeFromCart(String productId) {
    cart.removeWhere((e) => e.productId == productId);
    notifyListeners();
  }

  Future<String> createOrder() async {
    if (cart.isEmpty) {
      throw Exception('Корзина пуста');
    }
    final items = cart.map((e) => e.toOrderJson()).toList();
    final res = await api.post('/api/orders', {'table': table, 'items': items});
    // Try to get an ID from response
    String id = '';
    if (res is Map) {
      id = extractUuid(res['id'] ?? res['orderId'] ?? res['uuid']);
      if (id.isEmpty && res['data'] != null) id = extractUuid(res['data']);
    } else {
      id = extractUuid(res);
    }
    currentOrderId = id.isNotEmpty ? id : currentOrderId;
    // clear cart after creating order
    cart.clear();
    // persist
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('orderId', currentOrderId ?? '');
    if (id.isNotEmpty) {
      myOrderIds.add(id);
      await prefs.setStringList('myOrderIds', myOrderIds.toList());
    }
    notifyListeners();
    return currentOrderId!;
  }

  Future<void> fetchOrders() async {
    final data = await api.get('/api/orders/recent');
    final dynamic raw = (data is List)
        ? data
        : (data is Map && data['orders'] is List ? data['orders'] : <dynamic>[]);
    final List<OrderSummary> mapped = List<OrderSummary>.from(
      (raw as List).map((e) => OrderSummary.fromJson(Map<String, dynamic>.from(e))),
    );
    // Показываем только заказы, созданные этим клиентом (по списку myOrderIds)
    final List<OrderSummary> filtered = mapped.where((o) => myOrderIds.contains(o.id)).toList();
    // Очистим локальный список от закрытых (отсутствующих в recent)
    final presentIds = filtered.map((e) => e.id).toSet();
    // Remove IDs that are no longer present (orders closed or disappeared from recent)
    final toRemove = myOrderIds.where((id) => !presentIds.contains(id)).toList();
    if (toRemove.isNotEmpty) {
      for (final id in toRemove) {
        myOrderIds.remove(id);
      }
      final prefs = await SharedPreferences.getInstance();
      await prefs.setStringList('myOrderIds', myOrderIds.toList());
    }
    orders
      ..clear()
      ..addAll(filtered);
    notifyListeners();
  }

  Future<double> fetchOrderTotal(String orderId) async {
    final data = await api.get('/api/orders/$orderId/total');
    final sum = (data is Map && data['sum'] is num) ? (data['sum'] as num).toDouble() : 0.0;
    return sum;
  }

  Future<void> addItemsToOrder(String orderId, List<CartItem> items) async {
    await api.post('/api/orders/$orderId/items', {
      'items': items.map((e) => e.toOrderJson()).toList(),
    });
  }

  Future<void> payOrder(String orderId, {required double sum, required String kind}) async {
    await api.post('/api/orders/$orderId/pay', {'sum': sum, 'kind': kind});
  }

  Future<void> closeOrder(String orderId, {required bool needReceipt, String? email}) async {
    await api.post('/api/orders/$orderId/close', {
      'needReceipt': needReceipt,
      if (email != null && email.isNotEmpty) 'email': email,
    });
    // Удалить из локального списка активных
    myOrderIds.remove(orderId);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList('myOrderIds', myOrderIds.toList());
    await fetchOrders();
  }

  int get activeOrdersCount => orders.length;
}
