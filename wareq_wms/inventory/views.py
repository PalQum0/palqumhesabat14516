from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required, permission_required
from django.utils import timezone

from .models import (
    Item,
    StockMovement,
    SalePriceCategory,
    InventorySetting,
    OpeningStockEntry,
    SalePriceAdjustmentVoucher,
    SalePriceAdjustmentLine,
    ItemCategory,
    Unit,
    ItemUnitConversion,
)
from .forms import (
    ItemForm,
    StockAdjustmentForm,
    SalePriceCategoryForm,
    InventorySettingForm,
    OpeningStockEntryForm,
    PriceAdjustForm,
    ItemCategoryForm,
    UnitForm,
    ItemUnitConversionForm,
)
from django.db.models import Sum, F


def _save_item_unit_conversions_from_post(item, post_data):
    unit_ids = post_data.getlist("conv_unit")
    factors = post_data.getlist("conv_factor")
    ItemUnitConversion.objects.filter(item=item).delete()
    for unit_id, factor in zip(unit_ids, factors):
        if not unit_id or not factor:
            continue
        try:
            unit = Unit.objects.get(pk=int(unit_id), is_active=True)
            factor_value = int(factor)
            if factor_value <= 0:
                continue
            ItemUnitConversion.objects.create(item=item, unit=unit, factor=factor_value)
        except (ValueError, Unit.DoesNotExist):
            continue


# ----------------------------
# Dashboard
# ----------------------------
@login_required
def index(request):
    items = Item.objects.all()
    low_stock = items.filter(quantity__lte=F("min_stock")).count()
    out_of_stock = items.filter(quantity=0).count()

    movements = StockMovement.objects.select_related("item").order_by("-created_at")[:5]

    context = {
        "items": items,
        "total_items": items.count(),
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
        "recent_movements": movements,
    }
    return render(request, "inventory/index.html", context)


# ----------------------------
# Item List
# ----------------------------
@login_required
def item_list(request):
    query = request.GET.get("q")
    items = Item.objects.all()

    if query:
        items = items.filter(
            Q(name__icontains=query)
            | Q(sku__icontains=query)
            | Q(barcode__icontains=query)
            | Q(category__icontains=query)
            | Q(category_ref__name__icontains=query)
            | Q(supplier__name__icontains=query)
        )

    paginator = Paginator(items, 10)  # 10 per page
    page = request.GET.get("page")
    items_page = paginator.get_page(page)

    return render(request, "inventory/item_list.html", {"items": items_page, "query": query})


# ----------------------------
# Item Detail
# ----------------------------
@login_required
def item_detail(request, pk):
    item = get_object_or_404(Item, pk=pk)
    movements = item.movements.all()[:10]  # last 10 movements
    adjustment_form = StockAdjustmentForm()
    conversion_form = ItemUnitConversionForm()
    conversion_form.fields["unit"].queryset = Unit.objects.filter(is_active=True).order_by("name")

    if request.method == "POST":
        action = request.POST.get("action", "stock_adjust")
        if action == "unit_conversion":
            conversion_form = ItemUnitConversionForm(request.POST)
            conversion_form.fields["unit"].queryset = Unit.objects.filter(is_active=True).order_by("name")
            if conversion_form.is_valid():
                unit = conversion_form.cleaned_data["unit"]
                factor = conversion_form.cleaned_data["factor"]
                ItemUnitConversion.objects.update_or_create(
                    item=item, unit=unit, defaults={"factor": factor}
                )
                messages.success(request, "Unit conversion saved.")
                return redirect("inventory:item_detail", pk=item.id)
        else:
            adjustment_form = StockAdjustmentForm(request.POST)
            if adjustment_form.is_valid():
                amount = adjustment_form.cleaned_data["amount"]
                reason = adjustment_form.cleaned_data["reason"]
                try:
                    item.adjust_stock(amount, reason, user=request.user)
                    messages.success(request, f"Stock updated for {item.name}.")
                    return redirect("inventory:item_detail", pk=item.id)
                except Exception as e:
                    messages.error(request, str(e))

    return render(request, "inventory/item_detail.html", {
        "item": item,
        "movements": movements,
        "adjustment_form": adjustment_form,
        "conversion_form": conversion_form,
        "conversions": item.unit_conversions.select_related("unit").all(),
    })


# ----------------------------
# Create / Update / Delete
# ----------------------------
@login_required
def item_create(request):
    if request.method == "POST":
        form = ItemForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            if obj.category_ref and not obj.category:
                obj.category = obj.category_ref.name
            if obj.base_unit and obj.unit == Item.UnitChoices.PIECE:
                obj.unit = obj.base_unit.name.lower()[:20]
            obj.save()
            _save_item_unit_conversions_from_post(obj, request.POST)
            messages.success(request, "Item added successfully.")
            return redirect("inventory:item_list")
    else:
        form = ItemForm()
    return render(
        request,
        "inventory/item_form.html",
        {"form": form, "units": Unit.objects.filter(is_active=True).order_by("name"), "conversion_rows": []},
    )


@login_required
def item_update(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if request.method == "POST":
        form = ItemForm(request.POST, instance=item)
        if form.is_valid():
            obj = form.save(commit=False)
            if obj.category_ref and not obj.category:
                obj.category = obj.category_ref.name
            if obj.base_unit and obj.unit == Item.UnitChoices.PIECE:
                obj.unit = obj.base_unit.name.lower()[:20]
            obj.save()
            _save_item_unit_conversions_from_post(obj, request.POST)
            messages.success(request, f"Item {item.name} updated successfully.")
            return redirect("inventory:item_detail", pk=item.id)
    else:
        form = ItemForm(instance=item)
    conversion_rows = item.unit_conversions.select_related("unit").all()
    return render(
        request,
        "inventory/item_form.html",
        {
            "form": form,
            "item": item,
            "units": Unit.objects.filter(is_active=True).order_by("name"),
            "conversion_rows": conversion_rows,
        },
    )


@login_required
def item_delete(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if request.method == "POST":
        if item.quantity > 0:
            messages.error(request, f"Cannot delete {item.name}. Stock is not empty.")
            return redirect("inventory:item_detail", pk=item.id)
        item.delete()
        messages.warning(request, f"Item {item.name} deleted.")
        return redirect("inventory:item_list")
    return render(request, "inventory/item_confirm_delete.html", {"item": item})

def stock_report(request):
    """Report page for inventory stock levels."""
    items = Item.objects.all()

    stats = {
        "total_items": items.count(),
        "low_stock": items.filter(quantity__lte=F("min_stock")).count(),
        "out_of_stock": items.filter(quantity=0).count(),
        "total_quantity": items.aggregate(total=Sum("quantity"))["total"] or 0,
        "total_stock_value": items.aggregate(total=Sum(F("quantity") * F("cost_price")))["total"] or 0,
    }

    return render(request, "inventory/stock_report.html", {
        "stats": stats,
        "items": items.order_by("name"),
    })


# ----------------------------
# AJAX Endpoints
# ----------------------------
@login_required
def search_items(request):
    """Return JSON list of items for autocomplete search."""
    q = request.GET.get("q", "")
    items = Item.objects.filter(
        Q(name__icontains=q)
        | Q(sku__icontains=q)
        | Q(barcode__icontains=q)
        | Q(category__icontains=q)
        | Q(category_ref__name__icontains=q)
    )[:10]
    data = [
        {
            "id": i.id,
            "sku": i.sku,
            "barcode": i.barcode,
            "name": i.name,
            "category": i.category,
            "quantity": i.quantity,
            "price": str(i.price),
        }
        for i in items
    ]
    return JsonResponse(data, safe=False)


@login_required
@require_POST
@permission_required("inventory.change_item", raise_exception=True)
def update_stock(request, pk):
    """Adjust stock via AJAX."""
    item = get_object_or_404(Item, pk=pk)
    amount = int(request.POST.get("amount", 0))
    reason = request.POST.get("reason", "Manual update")
    try:
        item.adjust_stock(amount, reason, user=request.user)
        return JsonResponse({"success": True, "new_quantity": item.quantity})
    except Exception as e:
        return JsonResponse({"success": False, "error": str(e)})


@login_required
def validate_sku(request):
    """Live check if SKU exists."""
    sku = request.GET.get("sku", "")
    item_id = request.GET.get("item_id")
    qs = Item.objects.filter(sku=sku)
    if item_id:
        qs = qs.exclude(pk=item_id)
    exists = qs.exists()
    return JsonResponse({"exists": exists})


@login_required
def validate_barcode(request):
    """Live check if barcode exists."""
    barcode = request.GET.get("barcode", "")
    item_id = request.GET.get("item_id")
    if not barcode:
        return JsonResponse({"exists": False})
    qs = Item.objects.filter(barcode=barcode)
    if item_id:
        qs = qs.exclude(pk=item_id)
    return JsonResponse({"exists": qs.exists()})


@login_required
def inventory_definitions(request):
    return render(request, "inventory/definitions.html")


@login_required
def inventory_categories(request):
    if request.method == "POST":
        form = ItemCategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Inventory category saved.")
            return redirect("inventory:inventory_categories")
    else:
        form = ItemCategoryForm()
    rows = ItemCategory.objects.order_by("name")
    return render(request, "inventory/inventory_categories.html", {"form": form, "rows": rows})


@login_required
def inventory_units(request):
    if request.method == "POST":
        form = UnitForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Unit saved.")
            return redirect("inventory:inventory_units")
    else:
        form = UnitForm()
    rows = Unit.objects.order_by("name")
    return render(request, "inventory/inventory_units.html", {"form": form, "rows": rows})


@login_required
def sale_price_categories(request):
    if request.method == "POST":
        form = SalePriceCategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Sale price category saved.")
            return redirect("inventory:sale_price_categories")
    else:
        form = SalePriceCategoryForm()
    rows = SalePriceCategory.objects.all()
    return render(request, "inventory/sale_price_categories.html", {"form": form, "rows": rows})


@login_required
def inventory_settings(request):
    setting = InventorySetting.objects.first() or InventorySetting.objects.create()
    if request.method == "POST":
        form = InventorySettingForm(request.POST, instance=setting)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, "Inventory settings updated.")
            return redirect("inventory:inventory_settings")
    else:
        form = InventorySettingForm(instance=setting)
    return render(request, "inventory/inventory_settings.html", {"form": form})


@login_required
def stock_count_match(request):
    if request.method == "POST":
        item_id = request.POST.get("item_id")
        counted_qty = int(request.POST.get("counted_qty", 0))
        item = get_object_or_404(Item, pk=item_id)
        diff = counted_qty - item.quantity
        if diff != 0:
            item.adjust_stock(diff, "Stock count matching", user=request.user)
            messages.success(request, f"Stock matched for {item.name}.")
        else:
            messages.info(request, "No change needed.")
        return redirect("inventory:stock_count_match")
    items = Item.objects.order_by("name")
    return render(request, "inventory/stock_count_match.html", {"items": items})


@login_required
def opening_stock_balances(request):
    if request.method == "POST":
        form = OpeningStockEntryForm(request.POST)
        if form.is_valid():
            entry = form.save(commit=False)
            entry.created_by = request.user
            entry.save()
            entry.item.quantity = entry.quantity
            entry.item.cost_price = entry.cost_price
            entry.item.save(update_fields=["quantity", "cost_price", "updated_at"])
            messages.success(request, "Opening stock balance saved.")
            return redirect("inventory:opening_stock_balances")
    else:
        form = OpeningStockEntryForm()
    rows = OpeningStockEntry.objects.select_related("item")[:100]
    return render(request, "inventory/opening_stock_balances.html", {"form": form, "rows": rows})


@login_required
def adjust_zero_cost_prices(request):
    changed = None
    if request.method == "POST":
        percent = float(request.POST.get("percent", 60))
        qs = Item.objects.filter(cost_price=0).exclude(price=0)
        changed = qs.count()
        for i in qs:
            i.cost_price = (i.price * percent) / 100
            i.save(update_fields=["cost_price", "updated_at"])
        messages.success(request, f"Updated {changed} item(s) with zero cost.")
    return render(request, "inventory/adjust_zero_cost_prices.html", {"changed": changed})


@login_required
def adjust_sale_prices(request):
    if request.method == "POST":
        form = PriceAdjustForm(request.POST)
        if form.is_valid():
            item = form.cleaned_data["item"]
            old_price = item.price
            item.price = form.cleaned_data["new_price"]
            item.save(update_fields=["price", "updated_at"])
            messages.success(request, f"Price updated for {item.name}: {old_price} -> {item.price}")
            return redirect("inventory:adjust_sale_prices")
    else:
        form = PriceAdjustForm()
    return render(request, "inventory/adjust_sale_prices.html", {"form": form})


@login_required
def sale_price_adjustment_voucher(request):
    if request.method == "POST":
        form = PriceAdjustForm(request.POST)
        if form.is_valid():
            item = form.cleaned_data["item"]
            old_price = item.price
            new_price = form.cleaned_data["new_price"]
            voucher = SalePriceAdjustmentVoucher.objects.create(
                voucher_no=f"SPV-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                reason=form.cleaned_data["reason"],
                created_by=request.user,
            )
            SalePriceAdjustmentLine.objects.create(
                voucher=voucher, item=item, old_price=old_price, new_price=new_price
            )
            item.price = new_price
            item.save(update_fields=["price", "updated_at"])
            messages.success(request, f"Voucher {voucher.voucher_no} posted.")
            return redirect("inventory:sale_price_adjustment_voucher")
    else:
        form = PriceAdjustForm()
    rows = SalePriceAdjustmentVoucher.objects.prefetch_related("lines__item")[:50]
    return render(request, "inventory/sale_price_adjustment_voucher.html", {"form": form, "rows": rows})
