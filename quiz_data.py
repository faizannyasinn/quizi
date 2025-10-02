import random, json, os
from dataclasses import dataclass
from typing import List, Dict

@dataclass
class Question:
    id: int
    text: str
    choices: List[str]
    correct_index: int  # 0..3
    difficulty: str     # "Easy" | "Medium" | "Hard"

class QuizEngine:
    def __init__(self, bank: List[Question]):
        self.bank = bank

    def random_questions(self, n: int, difficulty: str) -> List[Question]:
        items = [q for q in self.bank if q.difficulty == difficulty]
        if len(items) < n:
            return random.sample(items, len(items))
        return random.sample(items, n)

# 60 GK questions (20 per difficulty) — you can extend via extra JSON file
QUIZ_BANK: List[Question] = [
    # Easy (1–20)
    Question(1, "What is the capital of France?", ["Paris", "Berlin", "Madrid", "Rome"], 0, "Easy"),
    Question(2, "Which planet is known as the Red Planet?", ["Venus", "Mars", "Jupiter", "Mercury"], 1, "Easy"),
    Question(3, "How many continents are there?", ["5", "6", "7", "8"], 2, "Easy"),
    Question(4, "Which ocean is the largest?", ["Indian", "Pacific", "Atlantic", "Arctic"], 1, "Easy"),
    Question(5, "Who wrote 'Romeo and Juliet'?", ["Shakespeare", "Hemingway", "Tolstoy", "Dickens"], 0, "Easy"),
    Question(6, "What is H2O commonly known as?", ["Salt", "Water", "Oxygen", "Hydrogen"], 1, "Easy"),
    Question(7, "Which animal is known as the King of the Jungle?", ["Elephant", "Tiger", "Lion", "Leopard"], 2, "Easy"),
    Question(8, "How many days are there in a leap year?", ["365", "366", "367", "364"], 1, "Easy"),
    Question(9, "What gas do plants absorb?", ["Oxygen", "Carbon Dioxide", "Nitrogen", "Helium"], 1, "Easy"),
    Question(10, "Which country is famous for sushi?", ["China", "Thailand", "Japan", "Korea"], 2, "Easy"),
    Question(11, "What is the tallest animal?", ["Giraffe", "Elephant", "Camel", "Horse"], 0, "Easy"),
    Question(12, "Which instrument has keys, pedals, and strings?", ["Guitar", "Piano", "Flute", "Violin"], 1, "Easy"),
    Question(13, "How many sides does a triangle have?", ["3", "4", "5", "6"], 0, "Easy"),
    Question(14, "The Great Pyramids are in which country?", ["Peru", "Mexico", "Egypt", "Iraq"], 2, "Easy"),
    Question(15, "What is the boiling point of water (°C)?", ["50", "90", "100", "120"], 2, "Easy"),
    Question(16, "Which bird is a symbol of peace?", ["Crow", "Dove", "Eagle", "Sparrow"], 1, "Easy"),
    Question(17, "What is the currency of the USA?", ["Euro", "Pound", "Dollar", "Yen"], 2, "Easy"),
    Question(18, "How many colors in a rainbow?", ["5", "6", "7", "8"], 2, "Easy"),
    Question(19, "What do bees make?", ["Butter", "Honey", "Jam", "Cheese"], 1, "Easy"),
    Question(20, "Which sport uses a racket and shuttlecock?", ["Tennis", "Badminton", "Squash", "Cricket"], 1, "Easy"),
    # Medium (21–40)
    Question(21, "Who painted the Mona Lisa?", ["Michelangelo", "Raphael", "Da Vinci", "Van Gogh"], 2, "Medium"),
    Question(22, "What is the chemical symbol for Gold?", ["Ag", "Au", "Gd", "Go"], 1, "Medium"),
    Question(23, "Which country hosted the 2016 Summer Olympics?", ["China", "Brazil", "UK", "Russia"], 1, "Medium"),
    Question(24, "What is the largest desert on Earth?", ["Sahara", "Gobi", "Arctic", "Atacama"], 0, "Medium"),
    Question(25, "E = mc² was proposed by?", ["Newton", "Einstein", "Bohr", "Tesla"], 1, "Medium"),
    Question(26, "Which organ detoxifies chemicals in the body?", ["Heart", "Liver", "Kidney", "Lungs"], 1, "Medium"),
    Question(27, "What is the hardest natural substance?", ["Iron", "Diamond", "Quartz", "Topaz"], 1, "Medium"),
    Question(28, "Which continent is the Nile River in?", ["Asia", "Africa", "Europe", "South America"], 1, "Medium"),
    Question(29, "Which language has the most native speakers?", ["English", "Spanish", "Mandarin", "Hindi"], 2, "Medium"),
    Question(30, "Who discovered penicillin?", ["Fleming", "Curie", "Pasteur", "Lister"], 0, "Medium"),
    Question(31, "How many bones in an adult human body?", ["206", "201", "210", "198"], 0, "Medium"),
    Question(32, "Which gas causes the greenhouse effect most?", ["CO2", "N2", "O2", "He"], 0, "Medium"),
    Question(33, "Which city is called the Big Apple?", ["Los Angeles", "Chicago", "New York", "Miami"], 2, "Medium"),
    Question(34, "Which instrument measures atmospheric pressure?", ["Thermometer", "Barometer", "Altimeter", "Hygrometer"], 1, "Medium"),
    Question(35, "What is the main language in Brazil?", ["Spanish", "Portuguese", "French", "English"], 1, "Medium"),
    Question(36, "Which war ended in 1945?", ["WWI", "WWII", "Cold War", "Korean War"], 1, "Medium"),
    Question(37, "CPU stands for?", ["Central Process Unit", "Central Processing Unit", "Computer Personal Unit", "Core Processing Utility"], 1, "Medium"),
    Question(38, "Speed of light approx?", ["3x10^5 m/s", "3x10^8 m/s", "3x10^6 m/s", "3x10^3 m/s"], 1, "Medium"),
    Question(39, "Which metal is liquid at room temp?", ["Mercury", "Lead", "Aluminum", "Tin"], 0, "Medium"),
    Question(40, "Mount Everest lies in?", ["India", "Nepal/China", "Bhutan", "Pakistan"], 1, "Medium"),
    # Hard (41–60)
    Question(41, "What is the smallest prime number?", ["0", "1", "2", "3"], 2, "Hard"),
    Question(42, "Who developed the theory of general relativity?", ["Newton", "Einstein", "Hawking", "Maxwell"], 1, "Hard"),
    Question(43, "Which country has the most time zones?", ["USA", "Russia", "France", "Canada"], 2, "Hard"),
    Question(44, "Heaviest naturally occurring element by atomic number?", ["Uranium", "Plutonium", "Osmium", "Lead"], 0, "Hard"),
    Question(45, "The Battle of Hastings occurred in which year?", ["1066", "1215", "1415", "1603"], 0, "Hard"),
    Question(46, "First programmer (Analytical Engine notes)?", ["Ada Lovelace", "Alan Turing", "John von Neumann", "Charles Babbage"], 0, "Hard"),
    Question(47, "Capital of Kazakhstan?", ["Astana", "Almaty", "Tashkent", "Bishkek"], 0, "Hard"),
    Question(48, "What is the SI unit of electric charge?", ["Volt", "Coulomb", "Ampere", "Ohm"], 1, "Hard"),
    Question(49, "Which vitamin is synthesized by sunlight?", ["Vitamin A", "Vitamin C", "Vitamin D", "Vitamin B12"], 2, "Hard"),
    Question(50, "Which is NOT a noble gas?", ["Neon", "Argon", "Chlorine", "Krypton"], 2, "Hard"),
    Question(51, "Author of 'One Hundred Years of Solitude'?", ["Marquez", "Borges", "Neruda", "Cortázar"], 0, "Hard"),
    Question(52, "Which element has the highest melting point?", ["Carbon", "Tungsten", "Iron", "Chromium"], 1, "Hard"),
    Question(53, "What does DNA stand for?", ["Deoxyribonucleic Acid", "Dioxyribose Nucleic Acid", "Deoxynucleic Acid", "Dideoxyribo Nucleic Acid"], 0, "Hard"),
    Question(54, "The term 'ostracism' originates from which ancient city-state?", ["Sparta", "Athens", "Corinth", "Thebes"], 1, "Hard"),
    Question(55, "Planck's constant symbol is?", ["k", "h", "c", "G"], 1, "Hard"),
    Question(56, "First person in space?", ["Yuri Gagarin", "Neil Armstrong", "Alan Shepard", "Valentina Tereshkova"], 0, "Hard"),
    Question(57, "Currency of Vietnam?", ["Baht", "Yuan", "Dong", "Riel"], 2, "Hard"),
    Question(58, "Largest internal organ in humans?", ["Brain", "Liver", "Lungs", "Skin"], 1, "Hard"),
    Question(59, "Which language family does Turkish belong to?", ["Turkic", "Indo-European", "Sino-Tibetan", "Afro-Asiatic"], 0, "Hard"),
    Question(60, "What is the longest river in the world (by most measurements)?", ["Nile", "Amazon", "Yangtze", "Mississippi"], 1, "Hard"),
]

# Optional: load extra questions from extra_questions.json if present
def _load_extra():
    try:
        path = os.path.join(os.path.dirname(__file__), "extra_questions.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                for item in data:
                    q = Question(
                        id=int(item["id"]),
                        text=item["text"],
                        choices=item["choices"],
                        correct_index=int(item["correct_index"]),
                        difficulty=item["difficulty"].capitalize(),
                    )
                    # prevent id collisions
                    if all(q.id != ex.id for ex in QUIZ_BANK):
                        QUIZ_BANK.append(q)
    except Exception:
        # Ignore malformed file silently for now
        pass

_load_extra()

QUIZ_MAP: Dict[int, Question] = {q.id: q for q in QUIZ_BANK}