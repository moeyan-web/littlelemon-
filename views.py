from django.shortcuts import get_object_or_404
from django.contrib.auth.models import User, Group
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from rest_framework.filters import OrderingFilter, SearchFilter
from .models import MenuItem, Category, Cart, Order, OrderItem
from .serializers import (MenuItemSerializer, CategorySerializer,
                           UserSerializer, CartSerializer, OrderSerializer)


def is_manager(user):
    return user.groups.filter(name='Manager').exists()

def is_delivery_crew(user):
    return user.groups.filter(name='Delivery crew').exists()


# --- Categories ---
class CategoriesView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminUser()]
        return [IsAuthenticated()]


# --- Menu Items ---
class MenuItemsView(generics.ListCreateAPIView):
    queryset = MenuItem.objects.all().select_related('category')
    serializer_class = MenuItemSerializer
    filter_backends = [OrderingFilter, SearchFilter]
    ordering_fields = ['price']
    search_fields = ['title', 'category__title']

    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsAdminUser()]
        return [IsAuthenticated()]


class SingleMenuItemView(generics.RetrieveUpdateDestroyAPIView):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer

    def get_permissions(self):
        if self.request.method == 'GET':
            return [IsAuthenticated()]
        return [IsAdminUser()]


# --- Manager Group ---
@api_view(['GET', 'POST'])
@permission_classes([IsAdminUser])
def managers(request):
    manager_group = Group.objects.get(name='Manager')
    if request.method == 'GET':
        managers = manager_group.user_set.all()
        serializer = UserSerializer(managers, many=True)
        return Response(serializer.data)
    if request.method == 'POST':
        username = request.data.get('username')
        user = get_object_or_404(User, username=username)
        manager_group.user_set.add(user)
        return Response({'message': 'user added to the manager group'}, status=200)


@api_view(['DELETE'])
@permission_classes([IsAdminUser])
def remove_manager(request, userId):
    user = get_object_or_404(User, pk=userId)
    manager_group = Group.objects.get(name='Manager')
    manager_group.user_set.remove(user)
    return Response({'message': 'user removed from manager group'})


# --- Delivery Crew Group ---
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def delivery_crew(request):
    if not (request.user.is_superuser or is_manager(request.user)):
        return Response({'message': 'Forbidden'}, status=403)
    delivery_group = Group.objects.get(name='Delivery crew')
    if request.method == 'GET':
        crew = delivery_group.user_set.all()
        serializer = UserSerializer(crew, many=True)
        return Response(serializer.data)
    if request.method == 'POST':
        username = request.data.get('username')
        user = get_object_or_404(User, username=username)
        delivery_group.user_set.add(user)
        return Response({'message': 'user added to delivery crew'}, status=200)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def remove_delivery_crew(request, userId):
    if not (request.user.is_superuser or is_manager(request.user)):
        return Response({'message': 'Forbidden'}, status=403)
    user = get_object_or_404(User, pk=userId)
    delivery_group = Group.objects.get(name='Delivery crew')
    delivery_group.user_set.remove(user)
    return Response({'message': 'user removed from delivery crew'})


# --- Cart ---
@api_view(['GET', 'POST', 'DELETE'])
@permission_classes([IsAuthenticated])
def cart(request):
    if request.method == 'GET':
        items = Cart.objects.filter(user=request.user)
        serializer = CartSerializer(items, many=True)
        return Response(serializer.data)
    if request.method == 'POST':
        serializer = CartSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=request.user)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)
    if request.method == 'DELETE':
        Cart.objects.filter(user=request.user).delete()
        return Response({'message': 'cart cleared'})


# --- Orders ---
@api_view(['GET', 'POST'])
@permission_classes([IsAuthenticated])
def orders(request):
    if request.method == 'GET':
        if request.user.is_superuser or is_manager(request.user):
            order_qs = Order.objects.all()
        elif is_delivery_crew(request.user):
            order_qs = Order.objects.filter(delivery_crew=request.user)
        else:
            order_qs = Order.objects.filter(user=request.user)
        serializer = OrderSerializer(order_qs, many=True)
        return Response(serializer.data)

    if request.method == 'POST':
        cart_items = Cart.objects.filter(user=request.user)
        if not cart_items.exists():
            return Response({'message': 'Cart is empty'}, status=400)
        total = sum(item.price for item in cart_items)
        order = Order.objects.create(user=request.user, total=total)
        for item in cart_items:
            OrderItem.objects.create(
                order=order, menuitem=item.menuitem,
                quantity=item.quantity, unit_price=item.unit_price, price=item.price
            )
        cart_items.delete()
        serializer = OrderSerializer(order)
        return Response(serializer.data, status=201)


@api_view(['GET', 'PUT', 'PATCH', 'DELETE'])
@permission_classes([IsAuthenticated])
def single_order(request, orderId):
    order = get_object_or_404(Order, pk=orderId)

    if request.method == 'GET':
        if not (request.user.is_superuser or is_manager(request.user)
                or order.user == request.user
                or order.delivery_crew == request.user):
            return Response({'message': 'Forbidden'}, status=403)
        serializer = OrderSerializer(order)
        return Response(serializer.data)

    if request.method in ['PUT', 'PATCH']:
        if request.user.is_superuser or is_manager(request.user):
            delivery_crew_id = request.data.get('delivery_crew')
            order_status = request.data.get('status')
            if delivery_crew_id:
                crew = get_object_or_404(User, pk=delivery_crew_id)
                order.delivery_crew = crew
            if order_status is not None:
                order.status = order_status
            order.save()
            return Response(OrderSerializer(order).data)
        elif is_delivery_crew(request.user) and order.delivery_crew == request.user:
            order.status = request.data.get('status', order.status)
            order.save()
            return Response(OrderSerializer(order).data)
        return Response({'message': 'Forbidden'}, status=403)

    if request.method == 'DELETE':
        if request.user.is_superuser or is_manager(request.user):
            order.delete()
            return Response({'message': 'order deleted'})
        return Response({'message': 'Forbidden'}, status=403)
