"""Public MCP contract. REST and the in-process Genie client share these schemas."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, AliasChoices
from accounts import Allergen, City


class Input(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", populate_by_name=True)


class Search(Input):
    city: City | None = None
    cuisine: str = Field(default="", max_length=70)
    query: str = Field(default="",max_length=100)
    diet: Literal["nonveg","veg","eggetarian","jain","any"] | None = None
    veg: bool = Field(default=False, validation_alias=AliasChoices("veg","veg_only","is_veg"))
    max_price: int | None = Field(None, ge=1, le=100000, validation_alias=AliasChoices("max_price","budget","max_total"))
    max_eta: int | None = Field(None, ge=1, le=180, validation_alias=AliasChoices("max_eta","minutes","max_eta_minutes"))
    min_rating: float = Field(0, ge=0, le=5)
    min_dish_rating: float = Field(0, ge=0, le=5)
    min_spice: int = Field(0, ge=0, le=5, validation_alias=AliasChoices("min_spice","spice","min_spice_level"))
    max_spice: int = Field(5, ge=0, le=5)
    exclude_allergens: list[Allergen] = Field(default_factory=list,validation_alias=AliasChoices("exclude_allergens","avoid","allergens"))
    quantity: int = Field(1,ge=1,le=20)
    sort: Literal["price","rating","eta","expensive","light"]="rating"


class Place(Input):
    confirmation_id: str = Field(min_length=1,max_length=100)


class Order(Input):
    order_id: str = Field(min_length=1,max_length=100,validation_alias=AliasChoices("order_id","order"))


class Swap(Input):
    dish_id: str
    replacement_id: str
    max_spice: int = Field(5,ge=0,le=5)


class Output(BaseModel):
    model_config = ConfigDict(extra="allow",strict=True)


class Item(Output):
    id: str
    name: str
    quantity: int
    price: int
    restaurant_id: str
    allergens: list[str]
    diet: str
    spice: int


class Bill(Output):
    items: list[Item]
    total: int
    delivery: int
    eta: int


class Restaurant(Output):
    id: str
    name: str
    cuisine: str
    city: str
    is_open: bool
    rating: float


class Dish(Output):
    id: str
    name: str
    price: int
    veg_type: str
    allergens: list[str]
    jain_friendly: bool
    spice_level: int
    eligible: bool


class Menu(Output):
    restaurant: Restaurant
    dishes: list[Dish]


class Restaurants(Output):
    restaurants: list[Restaurant]


class SearchResult(Restaurants):
    matches: list[Bill]
    filters: dict
    kind: str
    message: str


class Cart(Output):
    filters: dict
    cart: Bill | None = None
    blocked: list[str] | None = None
    warning: str | None = None


class Preview(Output):
    bill: Bill
    confirmation_id: str
    expires: float


class Placement(Output):
    order_id: str | None = None
    status: str | None = None
    ask_again: bool = False
    confirmation_id: str | None = None
    bill: Bill


class Tracked(Output):
    order_id: str
    status: Literal["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED","CANCELLED"]
    bill: Bill
    progress: float


class Advice(Output):
    kind: str
    message: str
    matches: list[Bill]


OUTPUTS = {
    "search_restaurants":SearchResult, "get_menu":Menu, "add_to_cart":Cart,
    "view_cart":Cart, "preview_order":Preview, "place_order":Placement,
    "track_order":Tracked, "cancel_order":Tracked, "swap_item":Cart,
    "set_quantity":Cart, "get_cart":Cart, "list_restaurants":Restaurants,
    "search_dishes":Cart, "ask_genie":Advice, "confirm_order":Placement,
}


def search_args(a, current):
    f = current.copy()
    if a.city and a.city != current["city"]:
        f.update(city=a.city, address="", lat=None, lng=None)
    if a.diet:
        f["diet"] = "any" if a.diet=="nonveg" else a.diet
    if a.veg and f["diet"]!="jain":
        f["diet"]="veg"
    f.update(query=a.query, cuisine=a.cuisine, restaurant_rating=a.min_rating,
             min_rating=a.min_dish_rating, spice=a.min_spice, max_spice=a.max_spice,
             avoid=sorted(set(current["avoid"])|set(a.exclude_allergens)),
             budget=a.max_price or current["budget"], minutes=a.max_eta or current["minutes"])
    return f, dict(quantity=a.quantity,sort=a.sort,light=a.sort=="light")
