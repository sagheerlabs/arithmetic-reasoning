"""Entities for word problems: globally diverse names, countable goods, containers, places."""

NAMES = """
Aaliyah Aarav Abdullah Abebe Ada Adaeze Adrian Afua Ahmed Aiko Aisha Akira Alejandro Alessia Ali Amara Amina Amir
Ana Anan Andrei Anika Anjali Antoine Anya Arjun Asha Astrid Ayesha Bao Beatriz Bilal Bruno Camila Carlos Chen Chidi
Chloe Chioma Daniel Dara Darius David Deepa Diego Dmitri Elena Elif Elijah Emeka Emma Esi Ethan Fatima Felipe Femi
Finn Freya Gabriel Gita Hana Hamza Hannah Hiroshi Hugo Ibrahim Ifeoma Ilya Imani Ines Isabel Ismail Ivan Jabari
Jamal Javier Jin Joao Jonas Jose Julia Kai Kaito Kamala Karim Kavya Keanu Kenji Khadija Kiran Kofi Lars Laila Lea
Leila Leon Liam Lina Lucas Luis Luca Mai Malik Mandla Marco Maria Mariam Mateo Maya Mehmet Mei Mia Min-jun Mira
Mohammed Musa Nadia Naledi Naomi Nia Nikhil Nina Noah Nour Obi Olga Oliver Omar Oscar Pablo Priya Rafael Rahul Ravi
Reza Rosa Ruth Sakura Samir Sana Santiago Sara Sebastian Seo-yeon Shreya Sipho Sofia Soren Suki Tariq Thandi Tomas
Tunde Valentina Vikram Wei Xavier Yara Yasmin Yuki Yusuf Zainab Zara Zeynep Zoe Ama Kwame Lerato Tendai Ngozi
Rania Selin Mehwish Haruto Yuna Joon Linh Minh Thao Arash Parisa Dalia Youssef Leandro Ximena Paulo Ingrid Magnus
Aleksander Kasia Petra Jakub Anouk Bram Ewa Matteo Giulia Siobhan Declan Moana Tane Aroha Kalani Leilani Owen Grace
""".split()

# singular, plural, category
_G = {
    "produce": "apple/apples orange/oranges banana/bananas pear/pears lemon/lemons mango/mangoes peach/peaches "
               "melon/melons coconut/coconuts pineapple/pineapples tomato/tomatoes potato/potatoes onion/onions "
               "carrot/carrots cucumber/cucumbers egg/eggs avocado/avocados plum/plums",
    "baked": "cookie/cookies cupcake/cupcakes muffin/muffins bagel/bagels loaf_of_bread/loaves_of_bread "
             "doughnut/doughnuts pretzel/pretzels croissant/croissants bread_roll/bread_rolls pie/pies "
             "scone/scones brownie/brownies",
    "food": "sandwich/sandwiches taco/tacos dumpling/dumplings samosa/samosas rice_ball/rice_balls "
            "pizza_slice/pizza_slices juice_box/juice_boxes yogurt_cup/yogurt_cups candy_bar/candy_bars "
            "bottle_of_water/bottles_of_water can_of_soup/cans_of_soup jar_of_jam/jars_of_jam spring_roll/spring_rolls",
    "stationery": "pencil/pencils pen/pens marker/markers crayon/crayons notebook/notebooks eraser/erasers "
                  "ruler/rulers postcard/postcards paintbrush/paintbrushes folder/folders",
    "toys": "marble/marbles balloon/balloons toy_car/toy_cars puzzle/puzzles ball/balls kite/kites "
            "board_game/board_games comic/comics book/books yo-yo/yo-yos",
    "collect": "sticker/stickers stamp/stamps card/cards shell/shells rock/rocks coin/coins bead/beads "
               "button/buttons badge/badges",
    "household": "candle/candles mug/mugs plate/plates bowl/bowls cup/cups spoon/spoons towel/towels "
                 "bar_of_soap/bars_of_soap battery/batteries light_bulb/light_bulbs cushion/cushions lamp/lamps",
    "hardware": "brick/bricks tile/tiles nail/nails screw/screws bolt/bolts plank/planks hinge/hinges",
    "clothing": "sock/socks hat/hats scarf/scarves glove/gloves shirt/shirts bracelet/bracelets "
                "keychain/keychains phone_case/phone_cases belt/belts",
    "meal": "pizza/pizzas burger/burgers burrito/burritos salad/salads wrap/wraps curry/curries "
            "bowl_of_ramen/bowls_of_ramen plate_of_pasta/plates_of_pasta noodle_box/noodle_boxes",
    "garden": "plant/plants flower/flowers rose/roses tulip/tulips seed_packet/seed_packets flower_pot/flower_pots",
    "big": "bicycle/bicycles tablet/tablets guitar/guitars skateboard/skateboards camera/cameras watch/watches "
           "backpack/backpacks scooter/scooters telescope/telescopes printer/printers keyboard/keyboards "
           "sewing_machine/sewing_machines",
}
GOODS = [(a.replace("_", " "), b.replace("_", " "), cat) for cat, words in _G.items()
         for a, b in (w.split("/") for w in words.split())]
SMALL = ("produce", "baked", "food", "stationery", "toys", "collect")
SHOP = ("produce", "baked", "food", "stationery", "toys", "household", "clothing", "garden")
MADE = ("stationery", "toys", "household", "hardware", "clothing")

CONTAINERS = [  # only ones roomy enough for any item: "30 jars with 51 bowls inside each" is nonsense
    ("box", "boxes"), ("crate", "crates"), ("basket", "baskets"), ("bin", "bins"), ("carton", "cartons"),
    ("shelf", "shelves"),
]

PLACES = [
    "bakery", "bookshop", "market", "school", "library", "toy shop", "garden centre", "cafe", "hardware store",
    "corner shop", "farm stand", "museum shop", "stationery shop", "fruit stall", "community centre", "food truck",
    "craft fair", "sports club", "pharmacy", "flower shop", "gift shop", "night market", "grocery store", "workshop",
]

# where each kind of goods is plausibly found ("a hardware store holding spring rolls" reads as nonsense)
PLACES_FOR = {
    "produce": ("market", "grocery store", "farm stand", "fruit stall", "corner shop", "school"),
    "baked": ("bakery", "cafe", "market", "grocery store", "corner shop", "night market", "community centre", "school"),
    "food": ("cafe", "grocery store", "corner shop", "food truck", "night market", "market", "school"),
    "meal": ("cafe", "food truck", "night market", "market"),
    "stationery": ("stationery shop", "bookshop", "school", "library", "corner shop", "gift shop", "museum shop"),
    "toys": ("toy shop", "gift shop", "school", "community centre", "market", "craft fair"),
    "collect": ("gift shop", "museum shop", "market", "craft fair", "school", "library"),
    "household": ("market", "corner shop", "gift shop", "craft fair", "community centre"),
    "hardware": ("hardware store", "workshop", "market"),
    "clothing": ("market", "gift shop", "museum shop", "night market", "sports club"),
    "garden": ("garden centre", "flower shop", "market", "farm stand"),
    "big": ("market", "community centre", "school"),
}
