from django.contrib import admin

from station.models import (
    Crew,
    Journey,
    Order,
    Route,
    Station,
    Ticket,
    Train,
    TrainType,
)


@admin.register(Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ("name", "latitude", "longitude")
    search_fields = ("name",)


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("source", "destination", "distance")
    list_select_related = ("source", "destination")
    search_fields = ("source__name", "destination__name")


@admin.register(TrainType)
class TrainTypeAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Train)
class TrainAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "train_type",
        "cargo_num",
        "places_in_cargo",
        "capacity",
    )
    list_filter = ("train_type",)
    list_select_related = ("train_type",)
    search_fields = ("name",)


@admin.register(Crew)
class CrewAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name")
    search_fields = ("first_name", "last_name")


@admin.register(Journey)
class JourneyAdmin(admin.ModelAdmin):
    list_display = ("route", "train", "departure_time", "arrival_time")
    list_select_related = ("route__source", "route__destination", "train")
    list_filter = ("train__train_type",)
    search_fields = ("route__source__name", "route__destination__name")
    filter_horizontal = ("crew",)
    date_hierarchy = "departure_time"


class TicketInline(admin.TabularInline):
    model = Ticket
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "created_at")
    list_select_related = ("user",)
    inlines = (TicketInline,)


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("journey", "cargo", "seat", "order")
    list_select_related = ("journey__route", "order")
