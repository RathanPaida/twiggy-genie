"""Build the fictional six-city practice catalog. Run with python data/make_sample.py."""
import json
from pathlib import Path

cities = {"Hyderabad": (17.39, 78.49), "Bengaluru": (12.97, 77.59), "Chennai": (13.08, 80.27),
          "Delhi": (28.61, 77.21), "Mumbai": (19.08, 72.88), "Pune": (18.52, 73.86)}
# Rows are specialties, columns follow the city order above.
VENUES = """All-day kitchen|Lotus Kitchen|Cubbon Pantry|Marina Lunch Club|Jamun Courtyard|Harbour Plate|Deccan Dining Room
South Indian tiffin|Steam and Stone|Mallige Tiffins|Mylapore Batter House|Curry Leaf Cafe|Udupi Window|Dosa Ghar
Dum biryani|Nizam Handi|Sandalwood Dum|Bay Leaf Biryani|Old City Deg|Konkan Handi|Saffron Pot
Punjabi curries|Dhaba Junction|Five Rivers|Golden Kadai|Amritsar Lane|Copper Katori|Fields of Punjab
Himalayan dumplings|Cloud Peak Momos|Hillside Steamer|Snow Lion Kitchen|Dumpling Alley|Bamboo Basket|Himalayan Fold
Street chaat|Chaat Chowk|Tangy Corner|Tamarind Stop|Chandni Chaat|Chowpatty Crunch|Puri Cart
Coastal seafood|Pearl Coast|Coastal Catch|Catamaran Curry|Malabar Tide|Koli Wharf|Coconut Bay
Bakery|Oven Lane|Crumb Studio|Sugar Wharf|Cocoa Verandah|Bandra Bakehouse|Buttercup Bakes
Rice bowls|Grain Garden|Rice and Spice|Paddy Field|Basmati Box|Grain Mill|Rice Republic
Kathi rolls|Roll Room|Church Street Rolls|Wrap Station|Kathi Crossing|Roti Rollers|Roll Express
Lentils and grains|Dal Diaries|Pulse Pantry|Lentil Leaf|Handi Dal|Dal and Grain|Yellow Lentil
Fresh salads|Green Terrace|Sprout Yard|Garden Bowl|Lime Grove|Fresh Fork|Harvest Bowl
Wok noodles|Wok Works|Noodle Loft|Red Lantern Wok|Dragon Pan|Chilli Wok|Noodle Corner
Chicken grills|Ember Court|Charcoal Club|Smoky Skewers|Flame Gully|Grill Deck|Coal and Clove
Indian breakfast|Morning Bell|Dawn Canteen|Sunrise Mess|Breakfast Bazaar|First Local|Early Poha
Indian sweets|Mithai Mahal|Sweet Petal|Jaggery House|Kesar Lane|Silver Leaf Sweets|Sugar Courtyard
Soups|Broth Bar|Soup Garden|Pepper Pot|Winter Ladle|Supper Kettle|Soup Cellar
Stuffed breads|Paratha Point|Tawa Tales|Wheat Hearth|Paratha Wali Gali|Tawa Corner|Hot Griddle
Fruit drinks|Juice Bazaar|Orchard Press|Fruit Pier|Sherbet Stall|Island Cooler|Fruit Cart
Tea-time snacks|Evening Adda|Snack Bench|Beach Bites|Tea Break Kitchen|Monsoon Bites|Snack Katta"""
venues = [line.split("|") for line in VENUES.splitlines()]

# Each all-day kitchen has its own accompaniments. The first city serves the
# standalone dish. Tags describe the fictional recipe, not real-world foods.
CLASSICS = """Plain Dosa|South Indian|90|1|jain||Crisp rice and lentil crepe
Masala Dosa|South Indian|115|3|veg|mustard|Rice crepe folded around mustard-tempered potatoes
Idli Sambar|South Indian|85|1|veg|mustard|Steamed rice cakes in lentil stew with mustard seeds
Veg Biryani|Hyderabadi|210|4|veg|dairy|Basmati and vegetables layered with mint and curd
Chicken Biryani|Hyderabadi|275|5|nonveg|dairy|Spiced chicken and rice cooked with yogurt and saffron
Egg Fried Rice|Chinese|180|3|egg|egg,soy|Wok-tossed rice with scrambled egg and tamari
Paneer Tikka|Punjabi|230|4|veg|dairy|Charred paneer cubes with capsicum and hung curd
Peanut Chaat|Street Food|95|3|veg|peanut|Roasted peanuts tossed with tomatoes and lime
Jain Dal Rice|Gujarati|155|1|jain||Yellow lentils and steamed rice seasoned with cumin
Butter Naan|Punjabi|65|0|veg|gluten,dairy|Tandoor-baked wheat flatbread finished with butter
Chole Bhature|Punjabi|165|3|veg|gluten,dairy|Chickpea curry with puffed wheat bread made with curd
Poha|Maharashtrian|80|2|veg|peanut,mustard|Flattened rice with peanuts, curry leaves and mustard seeds
Rajma Rice|Punjabi|165|2|veg||Kidney beans in tomato gravy over long-grain rice
Prawn Curry|Goan|340|4|nonveg|shellfish|Prawns simmered in coconut and kokum gravy
Mango Lassi|Punjabi|105|0|jain|dairy|Ripe mango blended with chilled yogurt
Veg Momos|Tibetan|125|2|veg|gluten|Steamed wheat dumplings filled with cabbage and carrot
Hakka Noodles|Chinese|190|3|veg|soy,gluten|Wheat noodles stir-fried with soy sauce and peppers
Gujarati Thali|Gujarati|280|2|veg|gluten,dairy,soy|Wheat roti, dal, soy nuggets and curd
Fish Fry|Goan|300|4|nonveg|fish|Fish fillet in a crisp chilli and rice flour crust
Kaju Katli|Indian|130|0|jain|tree_nut|Diamond-shaped cashew sweets with cardamom
Chocolate Cake|Bakery|140|0|egg|egg,dairy,gluten|Cocoa sponge made with egg, milk and wheat flour
Tomato Soup|Continental|120|1|veg||Roasted tomatoes blended with basil and black pepper
Sesame Toast|Chinese|145|2|veg|sesame,gluten|Golden wheat toast with a toasted sesame crust
Chicken Tikka|Punjabi|310|4|nonveg|dairy|Chicken marinated in yogurt and grilled over charcoal
Chef Special Bhel|Street Food|175|3|veg|peanut|Puffed rice and tamarind topped with groundnuts"""

# Accompaniments use the same allergen profile as the base recipe.
SAVOURY = ["Mint Chutney", "Tomato Relish", "Cucumber Salad", "Lime Pickle", "Coriander Chutney"]
SWEET = ["Saffron", "Rose Petals", "Pomegranate", "Coconut Flakes", "Dates"]


def classics(city):
    for line in CLASSICS.splitlines():
        name, cuisine, price, spice, kind, tags, description = line.split("|")
        if city:
            options = SWEET if name in ("Mango Lassi", "Kaju Katli", "Chocolate Cake") else SAVOURY
            extra = options[city - 1]
            name += f" with {extra}"
            description += f", served with {extra.lower()}"
        yield name, cuisine, int(price) + city * 5, int(spice), kind, tags, description + "."


# Five ingredients, five preparations and six rotating accompaniments per
# specialty. Each ingredient/preparation pair gets a different side in each
# city. Derive the label, description and dietary metadata together.
# Header: cuisine | starting price | heat | diet | common allergens
# Individual ingredients, preparations or sides may add a tag after a colon.
SPECIALTIES = """South Indian|85|2|veg|
Tomato,Spinach,Onion,Sweet Corn,Capsicum
Uttapam,Set Dosa,Paniyaram,Rava Dosa:gluten,Masala Idli
Coconut Chutney,Peanut Chutney:peanut,Mint Chutney,Ginger Relish,Spiced Curd:dairy,Sambar:mustard

Hyderabadi|220|4|veg|dairy
Jackfruit,Mushroom,Paneer,Green Pea,Baby Corn
Dum Biryani,Pulao,Tahari,Handi Biryani,Saffron Rice
Mint Raita,Cucumber Raita,Mirchi Salan:peanut,Onion Raita,Boondi Raita,Tomato Salan:sesame

Punjabi|175|3|veg|dairy
Paneer,Potato,Chickpea,Green Pea,Mushroom
Masala,Korma:tree_nut,Saag,Makhani,Do Pyaza
Jeera Rice,Phulka:gluten,Garlic Naan:gluten,Peas Pulao,Lachha Paratha:gluten,Missi Roti:gluten

Tibetan|115|2|veg|gluten
Spinach,Cabbage,Tofu:soy,Mushroom,Paneer:dairy
Steamed Momos,Fried Momos,Jhol Momos:sesame,Chilli Momos,Tandoori Momos:dairy
Chilli Oil,Garlic Dip,Tomato Achar,Spring Onion Broth,Sesame Dip:sesame,Soy Dip:soy

Street Food|85|3|veg|
Aloo,Chana,Moong Sprout,Corn,Ragda
Papdi Chaat:gluten,Sev Puri:gluten,Bhel,Katori Chaat:gluten,Dahi Chaat:dairy
Raw Mango,Tamarind Sauce,Pomegranate,Green Chutney,Roasted Peanuts:peanut,Masala Curd:dairy

Coastal|295|4|nonveg|
Pomfret:fish,Prawn:shellfish,Kingfish:fish,Crab:shellfish,Mackerel:fish
Coconut Curry,Tawa Fry,Pepper Roast,Kokum Curry,Masala Fry
Red Rice,Neer Dosa,Appam,Lemon Rice:mustard,Steamed Rice,Coconut Rice

Bakery|110|0|egg|egg,dairy,gluten
Vanilla,Lemon,Cocoa,Coffee,Orange
Sponge Cake,Muffin,Butter Cookie,Loaf Cake,Cupcake
Dark Chocolate,Caramel,Vanilla Cream,Almond Crumble:tree_nut,Berry Compote,Honey Glaze

Indian|145|2|veg|
Chickpea,Black Bean,Green Gram,Mushroom,Spinach
Rice Bowl,Millet Bowl,Quinoa Bowl,Brown Rice Bowl,Barley Bowl:gluten
Cucumber Salsa,Grilled Corn,Pickled Onion,Herb Yogurt:dairy,Roasted Tomato,Toasted Sesame:sesame

Kolkata|135|3|veg|gluten
Aloo Tikki,Paneer Tikka:dairy,Soya Chaap:soy,Chana Masala,Vegetable Seekh
Kathi Roll,Rumali Wrap,Paratha Roll,Frankie,Whole Wheat Wrap
Mint Sauce,Pickled Cabbage,Green Chutney,Lime Slaw,Chilli Relish,Garlic Yogurt:dairy

Indian|140|2|veg|
Moong Dal,Masoor Dal,Toor Dal,Chana Dal,Urad Dal
Tadka,Fry,Khichdi,Palak,Curry
Jeera Papad,Plain Curd:dairy,Millet Roti,Mango Pickle,Cucumber Raita:dairy,Rice Crisps

Continental|155|1|veg|
Cucumber,Beetroot,Carrot,Chickpea,Avocado
Garden Salad,Quinoa Salad,Pasta Salad:gluten,Millet Salad,Lettuce Cups
Lemon Dressing,Sunflower Seeds,Feta:dairy,Walnuts:tree_nut,Balsamic Dressing,Herb Oil

Chinese|165|3|veg|soy,gluten
Tofu,Stir-Fried Vegetable,Broccoli,Mushroom,Baby Corn
Hakka Noodles,Chilli Garlic Noodles,Chow Mein,Schezwan Noodles,Lo Mein
Chilli Oil,Toasted Garlic,Spring Onions,Bean Sprouts,Crushed Peanuts:peanut,Sesame Seeds:sesame

North Indian|235|4|nonveg|dairy
Mint,Garlic,Kashmiri Chilli,Black Pepper,Lemon
Chicken Tikka,Chicken Seekh Kebab,Chicken Wings,Chicken Malai Kebab,Chicken Tangdi
Mint Dip,Onion Rings:gluten,Roomali Roti:gluten,Grilled Peppers,Laccha Onion,Yogurt Dip

Indian|75|2|veg|mustard
Green Pea,Carrot,Tomato,Sweet Corn,Capsicum
Poha,Upma:gluten,Semiya Upma:gluten,Millet Upma,Rice Sevai
Curry Leaf Podi,Coconut Chutney,Peanut Chutney:peanut,Lime Pickle,Ginger Chutney,Fresh Curd:dairy

Indian Sweets|100|0|jain|dairy
Saffron,Rose,Cardamom,Coconut,Mango
Kulfi,Phirni,Rabri,Shrikhand,Sandesh
Pistachios:tree_nut,Almonds:tree_nut,Silver Leaf,Cashews:tree_nut,Raisins,Date Syrup

Continental|115|1|veg|
Pumpkin,Carrot,Mushroom,Tomato,Spinach
Pepper Soup,Herb Soup,Bisque:dairy,Garlic Soup,Cream Soup:dairy
Croutons:gluten,Roasted Seeds,Basil Oil,Garlic Bread:gluten,Sour Cream:dairy,Chilli Flakes

Punjabi|100|2|veg|gluten
Aloo,Gobi,Methi,Paneer:dairy,Mooli
Paratha,Kulcha,Naan,Stuffed Roti,Tawa Flatbread
White Butter:dairy,Mango Pickle,Plain Curd:dairy,Mint Raita:dairy,Chole,Green Chutney

Indian|90|0|jain|
Mango,Pineapple,Strawberry,Peach,Banana
Fruit Blend,Cooler,Smoothie:dairy,Lassi:dairy,Milkshake:dairy
Fresh Mint,Honey,Chia Seeds,Rose Syrup,Basil Seeds,Crushed Ice

Street Food|70|2|veg|
Onion,Spinach,Potato,Cauliflower,Sweet Corn
Pakora,Samosa:gluten,Cutlet:gluten,Bonda,Tempura:gluten
Mint Chutney,Garlic Dip,Peanut Chutney:peanut,Tomato Sauce,Date Chutney,Tamarind Dip"""


def component(value):
    name, _, allergen = value.partition(":")
    return name, allergen


def specialty(block, city):
    header, ingredients, styles, sides = block.splitlines()
    cuisine, price, spice, diet, common = header.split("|")
    sides = sides.split(",")
    for i, ingredient in enumerate(ingredients.split(",")):
        for j, style in enumerate(styles.split(",")):
            k = (city + i + j) % len(sides)
            parts = [component(p) for p in (ingredient, style, sides[k])]
            (base, method, extra), tags = zip(*parts)
            allergens = sorted(set([*common.split(","), *tags]) - {""})
            name = f"{base} {method} with {extra}"
            description = f"{method} made with {base.lower()}, served with {extra.lower()}."
            yield name, cuisine, int(price) + 10 * i + 5 * j + 5 * k, int(spice), diet, ",".join(allergens), description


def generate():
    restaurants, dishes = [], []
    menus = SPECIALTIES.split("\n\n")
    for column, (city, (lat, lon)) in enumerate(cities.items()):
        for i, (theme, *names) in enumerate(venues):
            rid = str(len(restaurants) + 1)
            restaurants.append(dict(id=rid, name=names[column], city=city,
                                    description=f"{theme} in {city}.",
                                    lat=round(lat + (i % 5 - 2) / 100, 4),
                                    lon=round(lon + (i // 5 - 1) / 100, 4),
                                    prep_minutes=12 + i, is_open=i != 19))
            menu = classics(column) if i == 0 else specialty(menus[i - 1], column)
            for name, cuisine, price, spice, kind, tags, description in menu:
                dishes.append(dict(id=str(len(dishes) + 1), restaurant_id=rid, name=name,
                                   cuisine=cuisine, description=description, price=price, spice=spice,
                                   food_type="veg" if kind == "jain" else kind, jain=kind == "jain",
                                   allergens=tags.split(",") if tags else []))
    return restaurants, dishes


if __name__ == "__main__":
    for filename, rows in zip(("restaurants", "dishes"), generate()):
        Path(__file__).with_name(filename + ".json").write_text(
            "[\n" + ",\n".join(map(json.dumps, rows)) + "\n]\n", encoding="utf-8")
        print(f"{len(rows)} {filename}")
