import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "thirukkural.json"
KATHEESH = Path(
    r"C:\Users\durai\.copilot\session-state\ee9ded68-2ba5-429d-849a-a2fc70f2b9e7\katheesh.json"
)
MOTION = ROOT / "motion"


RAIN_STORIES = {
    11: ("மழை இல்லாத உலகத்தை நினைச்சுப் பாருங்க!", "மழை பெய்யாத பூமி | எல்லா உயிரும் மெல்ல தேய்ந்தது.", "வானம் தன் முகத்தைத் திறந்து | மழை நனைந்தது.", "நிலம் பசுமை பெற்றது | நீர் மீண்டும் உயிர் கொடுத்தது.", "அந்த மழைதான் உலகுக்கு அமிர்தம்.", "மழைநீங்கும் உலகம் தளரும்; மழை உலகை மீட்டெடுக்கும்."),
    12: ("ஒரு தோட்டத்துக்கு தண்ணீர் கிடைக்கலை!", "உலர்ந்த நிலம் | ஒரு விதைக்கும் கூத்தவிடமில்லை.", "மழை வந்ததும் | நிலம் ஆழம் வரை நனைந்தது.", "விதை முளைத்து கனி தந்தது | பசியும் ஓய்ந்தது.", "மழை உணவையும், உயிரையும் வழங்குகிறது.", "மழை தரும் உணவு = வாழ்க்கைக்குத் தரும் வளம்."),
    13: ("மேகம் வந்தது; ஆனா மழை இல்லை!", "வானம் மேகங்கள் மறைத்தது | ஆனா மழையில்லை.", "வயல்வெளி காய்ந்தது | பசிக்குரல் பெருகியது.", "காலியான குடங்களை வைத்த இடம் | நம்பிக்கை தொலைந்தது.", "மழை வந்திடாமல் வாக்கைக் துரோகித்தால் பசி அதிகரிக்கும்.", "மழை நம்பிக்கை; நிறைவாக வந்தால் வாழ்க்கை வளரும்."),
    14: ("வயலே நின்றது; மாடுகள் ஏன் வேலை செய்யல?", "உழவர் வயலில் நின்றார் | மழை குறையத் தொடங்கியது.", "மாடுகளுக்குப் புல் இல்லை | கலப்பை நகரவில்லை.", "மழை வந்து நிலம் நனைந்தது | உழவும் மீண்டது.", "மழையின் வளமே உழவின் உயிர்.", "மழை வளந்தந்தால், உழவு உயிர் பெறும்."),
    15: ("ஒரு கிராமம் மழையில்லாமல் வறண்டது!", "மழை இல்லாததால் | கிராமம் வறண்டது.", "கிணறு வற்றியது; | கூண்டுகளில் பசி நெருக்கம்.", "மழை விழுந்ததும் | நீர் மீண்டும் ஓடியது.", "மழை இழப்பை உருவாக்கியும், மீண்டும் செழிப்பை தரும்.", "மழை வந்தால் மீட்பு; வறட்சி வந்தால் வீழ்ச்சி."),
    16: ("வானம் தன் அரக்குடைப்பு எங்கே?", "மேகம் பெரிதாக இருந்தது | ஆனா துளி விழவில்லை.", "காய்ந்த நிலத்தில் புல் இல்லை | மரமும் சோர்ந்தது.", "ஒரு துளி விழுந்ததும் | பச்சைத் தழைகள் முளைத்தன.", "துளி இல்லாமல் புல் கூட நிலைக்காது.", "ஒரு மழைத்துளி = ஒரு வாழ்க்கைதுளி."),
    17: ("கடலும் குன்றுமா?", "கடல் பெரிதாக இருந்தது | ஆனாலும் மழை தேவை.", "மேகம் நீரை எடுத்து | திருப்பித் தர மறுத்தது.", "கடல் மட்டம் குறைந்தது | வாழும் உயிர்களும் வறண்டன.", "கடல் கூட மழை தரும் மேகத்தைச் சார்ந்தது.", "தருவது மறந்தால் பெற்றதும் குறையும்."),
    18: ("வானம் வறண்டால் விழாக்கள் ஏன் முடங்கும்?", "ஆண்டு விழா வந்தது | வானம் வறண்டிருந்தது.", "வழிபாட்டுக்கு மலர் இல்லை | வாழ்வுக்கும் உணவு இல்லை.", "மழை பெய்ததும் | விழாவும் வழிபாடும் உயிர் பெற்றன.", "மழை இல்லாத உலகில் வழிபாடும் மகிழ்ச்சியும் வறண்டுவிடும்.", "மழை வந்தால் வழிபாடு, விழா, வாழ்வு."),
    19: ("நல்ல காரியம் செய்யும் நீர் எங்கே?", "தான் செய்யும் முயற்சிகள் நின்றன | தாகம் எங்கும்.", "உணவுமில்லை; | தானமும் தவமும் சாத்தியமில்லை.", "மழை வந்ததும் | நீர் ஓடியது, உள்ளமும் மலர்ந்தது.", "மழையில்லாமல் தானமும் தவமும் நிலைக்க முடியாது.", "நீர் வளம் = நல்வினைக்கு அடித்தளம்."),
    20: ("உயிர் வாழ நீர் எங்கே?", "குடம் காலியாகியது | வீடு உலகத்தோடு நின்றது.", "சாலை ஓடவில்லை | நடைமுறைகள் நிறுத்தப்பட்டன.", "மழை பெய்ததும் | ஓடும் நீரும் வாழ்க்கையும் மறுபடியும் தொடங்கின.", "நீரும் மழையும் உலகின் செயலுக்கு அடிப்படை.", "நீர் இல்லையெனில் வாழ்க்கை நின்று விடும்."),
}


RENUNCIATION_STORIES = {
    21: ("சிறந்த வாழ்க்கை எதிலே?", "ஆசைகள் சுமந்தவர் நடப்பதை பார்த்தார்.", "பணி, பற்று, பெயரைத் துறந்து | ஒரு வழிமுறையையே பிடித்தார்.", "அவருடைய வாழ்வே | மற்றவருக்கு வழிகாட்டியது.", "வாழ்வின் நெறியைத் துறந்தவரே உயர்ந்தவர்."),
    22: ("துறந்தவரின் பெருமையை அளக்க முடியுமா?", "ஒரு கடற்கரையில் | கல்லை எண்ணத் தொடங்கினார்.", "கணக்கிட்டுக் கொண்டே சென்றவர் | கடலின் அலைகளால் திகைத்தார்.", "துறந்தவரின் பெருமை | கணக்குக்கு அப்பாற்பட்டது.", "அளவிட முடியாதவர் = துறவின் உண்மைப் பெருமை."),
    23: ("இந்த உலகிலும் அடுத்த உலகிலும்?", "வாழ்க்கையின் இரண்டு பாதைகளை | முனிவர் ஆய்ந்தார்.", "இன்பத்தையும் பயத்தையும் தாண்டி | அறத்தைத் தேர்ந்தெடுத்தார்.", "அவருடைய பெருமை | உலகத்தில் விளங்கியது.", "இரு உலக நெறியையும் தெரிந்தவர் மிக்கவர்."),
    24: ("ஐந்து புலன்களை யார் காப்பார்?", "கண்ணும் காதும் மனமும் | கவனத்தை இழுத்தன.", "அறிவை கையாளாகப் பிடித்தான் | புலன்களைத் திருப்பினான்.", "தடுமாறிய புலன் | தர்மப் பாதையில் விழித்தது.", "புலன்களை கட்டுப்படுத்தும் அறிவே வித்தாகும்."),
    25: ("மன்னனின் சக்கரம் யார் தாண்டினார்?", "இறைவன் சொன்னார், | மனத்தை வென்றவர் சிறந்தவர்.", "ஐந்து புலன்களும் சமாதானமாயின | ஆயுதம் அகன்றது.", "அவரின் ஆற்றல் | வானத்தின் மன்னனையும் வியக்க வைத்தது.", "ஐந்து புலன்களை வென்றவரின் வீரமே சிறப்பு."),
    26: ("செய்வது கடினமா?", "இவர்களுக்கு கடினமாம் | அவர்கள் முன்னேறுவதில் தடை.", "சிறந்தவர் கடினத்தைத் தேர்ந்தார் | பயப்படாமல் செய்தார்.", "புலம்பி நிறுத்தவில்லை | முயற்சி வெற்றியைப் பிறப்பித்தது.", "பெரியவர் கடினத்தைச் செய்கிறார்."),
    27: ("உணர்வு இல்லாமல் உலகம்?", "சுவை, ஒளி, ஊறு, ஓசை, மணம் | ஐந்தும் கேட்டன.", "அவற்றை விளக்குவார் | மூன்று பாகமாகக் கவனித்தார்.", "சுவையும் ஒளியும் சேர்ந்தது | உலகின் ரகசியம் தெரிய வந்தது.", "ஐந்து உணர்வுகளின் வழி தெரிந்தவருக்கு உலகம் உரியது."),
    28: ("நிலைமொழி எந்த வித்தையை காட்டும்?", "மற்றவர்கள் பெருமையை | வெளிப்படுத்தியிருக்கிறார்கள்.", "உள்ளதையே சொன்னவர் | பழுதில்லாத வார்த்தையை வைத்தார்.", "அவர் சொல்லியது உண்மையானது | உலகமே அதை உணர்ந்தது.", "பொய்யற்ற சொல் பெருமையை வெளிப்படுத்தும்."),
    29: ("கோபமும் ஒரு மலை மீது?", "அறத்தின் மலை மீது நின்றவர் | அமைதியுடன் இருந்தார்.", "சீற்றம் வந்தாலும் | சில நொடியில் அடங்கிவிட்டது.", "அவர் கோபத்தைத் தாங்குவது கடினம் | ஆனால் நியாயம் இருந்தது.", "குணமுள்ளவர் கோபமும் அடங்காத வெகுளி."),
    30: ("எப்படி எல்லா உயிரிடமும் இனிமை?", "ஒரு குழந்தை எல்லா உயிரையும் பார்த்தது.", "வீட்டில் பூச்சி வந்ததும் | அது ஓடவில்லை.", "அவன் கருணையுடன் வெளியே அழைத்தான் | உயிர் நன்றியுடன் உயர்ந்தது.", "அறமுள்ளவர்கள் எல்லா உயிரிலும் கருணை கொண்டவர்."),
}

HOOK_EN = {
    11: "Imagine a world without rain.",
    12: "A garden has no water!",
    13: "The clouds came, but no rain.",
    14: "The fields are still. Why?",
    15: "A village dries up without rain.",
    16: "Where are the clouds' raindrops?",
    17: "Can even the sea diminish?",
    18: "Why do festivals stop without rain?",
    19: "Where is the water for good deeds?",
    20: "Where can life go without water?",
    21: "What makes a life truly great?",
    22: "Can the greatness of the renounced be measured?",
    23: "What of this world and the next?",
    24: "Who can guard the five senses?",
    25: "Who can outshine the king of heaven?",
    26: "Is the difficult really impossible?",
    27: "What can the senses teach us?",
    28: "What does a person's speech reveal?",
    29: "Can anger rise even on virtue's peak?",
    30: "How do we show kindness to every life?",
}

STORY_EN = {
    11: ["The earth dried up | every living thing began to fade.",
         "The sky opened | rain soaked the land.",
         "The earth turned green | water brought life back.",
         "Rain itself is the world's ambrosia."],
    12: ["The dry soil | could not feed a single seed.",
         "When rain came | the earth drank deeply.",
         "Seeds sprouted and bore fruit | hunger eased.",
         "Rain gives us both food and life."],
    13: ["Clouds covered the sky | but no rain fell.",
         "The fields dried up | hunger spread.",
         "Empty water pots | hope slipped away.",
         "When rain fails, hunger takes hold."],
    14: ["The farmer stood in the field | the rains had weakened.",
         "There was no fodder for the cattle | the plough stood still.",
         "Rain fell and soaked the earth | farming began again.",
         "Rain is the lifeblood of the farmer."],
    15: ["Without rain | the village dried up.",
         "The well ran dry | hunger filled every home.",
         "When rain fell | water flowed again.",
         "Rain can ruin, then restore."],
    16: ["The clouds gathered | but not a drop fell.",
         "No grass grew on the dry earth | even the trees were weary.",
         "One drop fell | green shoots appeared.",
         "Without rain, even grass cannot grow."],
    17: ["The sea was vast | yet it still needed rain.",
         "The clouds drew up water | but gave none back.",
         "The sea shrank | life around it dried.",
         "Even the sea depends on rain."],
    18: ["The annual festival arrived | but the skies were dry.",
         "There were no flowers for worship | no food for life.",
         "Rain fell | and worship and celebration returned.",
         "Without rain, life and celebration fade."],
    19: ["Good works came to a halt | thirst was everywhere.",
         "No food remained | charity and penance could not continue.",
         "Rain fell | water flowed and hearts opened.",
         "Without rain, generosity cannot flourish."],
    20: ["The pot was empty | the whole household came to a standstill.",
         "The streets fell quiet | daily life stopped.",
         "Rain fell | flowing water and life began again.",
         "Rain and water keep the world moving."],
    21: ["He watched a person walk, free of worldly attachments.",
         "Leaving work, desire and fame behind | they held to a virtuous path.",
         "Their life itself | became a guide to others.",
         "A life devoted to virtue is truly great."],
    22: ["On the shore | someone began counting the stones.",
         "They kept counting | then stood amazed at the waves.",
         "The renounced person's greatness | is beyond all measure.",
         "The greatness of renunciation cannot be counted."],
    23: ["The sage considered | the paths of both worlds.",
         "Beyond pleasure and fear | they chose virtue.",
         "Their greatness | shone throughout the world.",
         "Those who understand both paths shine through virtue."],
    24: ["The eyes, ears and mind | all pulled at his attention.",
         "He took wisdom as his goad | and turned the senses back.",
         "The restless senses | awoke to the path of virtue.",
         "Wisdom that guides the senses is a seed of greatness."],
    25: ["The Lord declared | the mind-conqueror is supreme.",
         "The five senses made peace | the weapons were laid down.",
         "Their strength | amazed even the king of heaven.",
         "Mastery of the five senses is true strength."],
    26: ["They said it was too hard | and let the challenge stop them.",
         "The great chose the difficult path | and faced it bravely.",
         "They did not give up | effort brought success.",
         "The great do what is difficult."],
    27: ["Taste, sight, touch, sound and smell | each called for attention.",
         "A wise person examined them | and understood their nature.",
         "Taste and sight came together | the world's secrets unfolded.",
         "The world opens to one who knows the senses."],
    28: ["Others spoke of greatness | but their words rang hollow.",
         "One person spoke only truth | and kept their words faultless.",
         "What they said was true | the world could see it.",
         "Truthful words reveal a person's greatness."],
    29: ["Standing on virtue's mountain | the sage remained calm.",
         "Even when anger came | it soon passed.",
         "Their anger was hard to bear | yet it came from justice.",
         "Even a virtuous person's anger is formidable."],
    30: ["A child noticed every living creature.",
         "When a small insect came inside | the child did not harm it.",
         "They gently guided it outside | the creature went free.",
         "The virtuous show kindness to every life."],
}

TAKEAWAY_EN = {
    11: "Rain sustains and restores the world.",
    12: "Rain brings food and quenches our thirst.",
    13: "Without rain, hunger spreads across the world.",
    14: "Rain is the source of farming's prosperity.",
    15: "Rain can destroy and restore.",
    16: "Every green shoot depends on rain.",
    17: "Even the sea depends on rain.",
    18: "Rain sustains worship and celebration.",
    19: "Rain makes charity and spiritual practice possible.",
    20: "Without rain, life and order cannot continue.",
    21: "The greatness of the renounced is the highest ideal.",
    22: "The greatness of the renounced cannot be measured.",
    23: "Those who understand both paths shine through virtue.",
    24: "Wisdom that restrains the senses leads to liberation.",
    25: "Mastery of the senses reveals extraordinary strength.",
    26: "Great people do what is difficult.",
    27: "One who understands the five senses understands the world.",
    28: "Faultless words reveal the speaker's greatness.",
    29: "The anger of the virtuous is hard to withstand.",
    30: "The truly righteous show compassion to every living being.",
}

CHAPTER_EN = {2: "The Blessing of Rain", 3: "The Greatness of Ascetics"}

VISUAL_PROFILES = {
    11: {"setting": "stepwell", "effect": "rain_splash", "labels": ["வறண்ட படிக்கிணறு", "மேகத்தின் வருகை", "நீரின் எழுச்சி", "மீண்ட வாழ்வு"],
         "moods": ["night", "storm", "morning", "day"], "camera": [530, 900, 1.16],
         "palette": {"sky": "#17243A", "far": "#765A45", "ground": "#C09A6A", "accent": "#55B8C0", "detail": "#F1D28B"},
         "character": {"name": "Malar", "look": "meera", "x": 315, "y": 1110, "scale": 0.72,
                       "appearance": {"kind": "woman", "skin": "#9B6041", "hair": "#21130F", "shirt": "#B94C3B", "shirt2": "#E8B84A", "pants": "#354B56", "shoe": "#2A1A12", "headwear": "wrap"}}},
    12: {"setting": "paddy_seedbed", "effect": "seed_motes", "labels": ["விதைப் பண்ணை", "விதையின் காத்திருப்பு", "முளைக்கும் வயல்", "அறுவடையின் மகிழ்ச்சி"],
         "moods": ["night", "night", "morning", "day"], "camera": [555, 890, 1.1],
         "palette": {"sky": "#20344A", "far": "#78884C", "ground": "#536C35", "accent": "#A7C75B", "detail": "#EAC56F"},
         "character": {"name": "Kavin", "look": "arun", "x": 775, "y": 1120, "scale": 0.7,
                       "appearance": {"kind": "man", "skin": "#A56D48", "hair": "#1D1712", "shirt": "#397A5D", "shirt2": "#D8B455", "pants": "#364C39", "shoe": "#302219", "headwear": "turban"}}},
    13: {"setting": "public_tap", "effect": "heat_shimmer", "labels": ["நகரத் தண்ணீர்த் தொட்டி", "காலிக் குடங்கள்", "திறந்த குழாய்", "பகிர்ந்த நீர்"],
         "moods": ["day", "storm", "morning", "day"], "camera": [525, 920, 1.2],
         "palette": {"sky": "#DFA56D", "far": "#896B66", "ground": "#A47856", "accent": "#4D9AA3", "detail": "#F5D99D"},
         "character": {"name": "Nila", "look": "meera", "x": 305, "y": 1115, "scale": 0.73,
                       "appearance": {"kind": "woman", "skin": "#C28A5E", "hair": "#261711", "shirt": "#526E9C", "shirt2": "#E5C17A", "pants": "#463A55", "shoe": "#2A1A12", "headwear": "scarf"}}},
    14: {"setting": "canal_plough", "effect": "canal_rivulets", "labels": ["கால்வாய் ஓரம்", "நின்ற கலப்பை", "நீரோடும் நிலம்", "உழவின் மீட்சி"],
         "moods": ["morning", "storm", "day", "day"], "camera": [555, 900, 1.13],
         "palette": {"sky": "#93B9C9", "far": "#77784B", "ground": "#805735", "accent": "#378D9A", "detail": "#E8C770"},
         "character": {"name": "Maran", "look": "arun", "x": 770, "y": 1110, "scale": 0.74,
                       "appearance": {"kind": "man", "skin": "#8F5C3E", "hair": "#211813", "shirt": "#A25432", "shirt2": "#E2B65C", "pants": "#425147", "shoe": "#261A12", "headwear": "strawhat", "beard": "#2B1B14"}}},
    15: {"setting": "rooftop_tanks", "effect": "storm_bolts", "labels": ["மாடித் தண்ணீர்த் தொட்டி", "வறட்சியின் அச்சம்", "மழைநீர் சேகரிப்பு", "நிரம்பிய குடியிருப்பு"],
         "moods": ["night", "storm", "morning", "day"], "camera": [535, 890, 1.19],
         "palette": {"sky": "#262F49", "far": "#647183", "ground": "#625B67", "accent": "#508EAE", "detail": "#F1CC83"},
         "character": {"name": "Devaki", "look": "thatha", "x": 310, "y": 1110, "scale": 0.72,
                       "appearance": {"kind": "woman", "skin": "#A36B4A", "hair": "#3A2219", "shirt": "#783E5A", "shirt2": "#D69A63", "pants": "#473F58", "shoe": "#2A1A12", "headwear": "hood"}}},
    16: {"setting": "rocky_plateau", "effect": "wind_seeds", "labels": ["பாறை மேய்ச்சல் நிலம்", "புல்லற்ற பாறை", "ஒரு துளியின் தடம்", "முளைத்த பசுமை"],
         "moods": ["day", "night", "morning", "day"], "camera": [535, 910, 1.1],
         "palette": {"sky": "#B9C4A0", "far": "#72795B", "ground": "#68523D", "accent": "#8BB65B", "detail": "#E6D58A"},
         "character": {"name": "Pavai", "look": "meera", "x": 770, "y": 1110, "scale": 0.68,
                       "appearance": {"kind": "woman", "skin": "#B77D57", "hair": "#19120F", "shirt": "#6B7951", "shirt2": "#D6B86A", "pants": "#443D32", "shoe": "#291C13", "headwear": "braid"}}},
    17: {"setting": "salt_coast", "effect": "tide_spray", "labels": ["உப்பளக் கரை", "சுருங்கும் அலைவாய்", "மேகம் திரும்பியது", "கடலின் நிறைவு"],
         "moods": ["night", "storm", "day", "morning"], "camera": [560, 900, 1.14],
         "palette": {"sky": "#304B63", "far": "#8FA6A0", "ground": "#B78E69", "accent": "#368A9A", "detail": "#F3D28A"},
         "character": {"name": "Aruvi", "look": "arun", "x": 310, "y": 1115, "scale": 0.72,
                       "appearance": {"kind": "man", "skin": "#A46C47", "hair": "#241911", "shirt": "#385C70", "shirt2": "#D9B66B", "pants": "#3C4645", "shoe": "#271B13", "headwear": "headband", "beard": "#38261A"}}},
    18: {"setting": "temple_festival", "effect": "marigold_petals", "labels": ["கோயில் திருவிழா", "வறண்ட மலர்ச் சந்தை", "விளக்கேற்றும் மழை", "மீண்ட கொண்டாட்டம்"],
         "moods": ["day", "night", "morning", "day"], "camera": [540, 890, 1.12],
         "palette": {"sky": "#A5A9C6", "far": "#A37555", "ground": "#78543D", "accent": "#C45B35", "detail": "#F5C960"},
         "character": {"name": "Kayal", "look": "meera", "x": 765, "y": 1110, "scale": 0.71,
                       "appearance": {"kind": "woman", "skin": "#A66B4A", "hair": "#21130F", "shirt": "#923C4B", "shirt2": "#F0C65E", "pants": "#55456A", "shoe": "#2A1A12", "headwear": "flower"}}},
    19: {"setting": "community_kitchen", "effect": "cooking_steam", "labels": ["ஊர்ப் பொதுச் சமையல்", "காலியான அடுப்பு", "கொதிக்கும் அன்னம்", "பகிர்ந்த உணவு"],
         "moods": ["night", "night", "morning", "day"], "camera": [550, 940, 1.17],
         "palette": {"sky": "#484050", "far": "#80614E", "ground": "#68513E", "accent": "#D2783E", "detail": "#F4D58C"},
         "character": {"name": "Jeyan", "look": "arun", "x": 760, "y": 1110, "scale": 0.7,
                       "appearance": {"kind": "man", "skin": "#995F40", "hair": "#21130F", "shirt": "#73513B", "shirt2": "#E5B05D", "pants": "#40353A", "shoe": "#261A12", "headwear": "cap", "apron": "#D4B689"}}},
    20: {"setting": "reservoir_gate", "effect": "spillway_flow", "labels": ["நகர நீர்த்தேக்கம்", "தாழ்ந்த நீர்மட்டம்", "திறந்த மதகு", "ஓடும் நகரம்"],
         "moods": ["day", "storm", "morning", "day"], "camera": [530, 915, 1.16],
         "palette": {"sky": "#92B5C0", "far": "#647A7B", "ground": "#655A4A", "accent": "#398B9F", "detail": "#F0D082"},
         "character": {"name": "Rithika", "look": "meera", "x": 310, "y": 1110, "scale": 0.72,
                       "appearance": {"kind": "woman", "skin": "#C08A68", "hair": "#231612", "shirt": "#3A7085", "shirt2": "#E6BD63", "pants": "#394952", "shoe": "#2A1A12", "headwear": "helmet"}}},
    21: {"setting": "banyan_hermitage", "effect": "banyan_leaves", "labels": ["ஆலமரத் தவமிடம்", "பற்றுகளின் சுமை", "அமைதியின் தேர்வு", "விடுதலையின் நிழல்"],
         "moods": ["day", "sepia", "morning", "day"], "camera": [540, 900, 1.13],
         "palette": {"sky": "#9DB18A", "far": "#536B48", "ground": "#584B38", "accent": "#A98A59", "detail": "#E8D19C"},
         "character": {"name": "Vaani", "look": "thatha", "x": 760, "y": 1110, "scale": 0.72,
                       "appearance": {"kind": "elder", "skin": "#A87455", "hair": "#E5DDC8", "shirt": "#B58452", "shirt2": "#E3CC98", "pants": "#4F5B47", "shoe": "#34251A", "beard": "#E5DDC8", "headwear": "none"}}},
    22: {"setting": "shell_cave", "effect": "cave_mist", "labels": ["கடற்குகை", "சிறு சிப்பிகளின் கணக்கு", "அலைகளின் அளவு", "அளவிலா பெருமை"],
         "moods": ["night", "storm", "night", "morning"], "camera": [555, 915, 1.12],
         "palette": {"sky": "#182C45", "far": "#4F6478", "ground": "#554C52", "accent": "#5CA9B4", "detail": "#E3C792"},
         "character": {"name": "Sethu", "look": "arun", "x": 320, "y": 1120, "scale": 0.7,
                       "appearance": {"kind": "elder", "skin": "#996547", "hair": "#DDD7CA", "shirt": "#435C75", "shirt2": "#B7925C", "pants": "#393D4A", "shoe": "#261A12", "beard": "#DDD7CA", "headwear": "hood"}}},
    23: {"setting": "crossroads_shrine", "effect": "crossroad_dust", "labels": ["நான்கு வழிச் சந்திப்பு", "இரு பாதைகள்", "நெறியின் தேர்வு", "ஒளிரும் வழி"],
         "moods": ["morning", "day", "sepia", "day"], "camera": [540, 920, 1.15],
         "palette": {"sky": "#E4B77D", "far": "#7D755B", "ground": "#A37B50", "accent": "#657B59", "detail": "#F4D58C"},
         "character": {"name": "Ilan", "look": "arun", "x": 760, "y": 1115, "scale": 0.69,
                       "appearance": {"kind": "man", "skin": "#AD724B", "hair": "#1E1511", "shirt": "#426B56", "shirt2": "#DAB765", "pants": "#4B4A43", "shoe": "#281B13", "headwear": "scarf", "bag": "#785637"}}},
    24: {"setting": "bamboo_grove", "effect": "bamboo_pollen", "labels": ["மூங்கில் வனம்", "ஐம்புலன் அழைப்பு", "அறிவின் கட்டுப்பாடு", "அமைதியான கவனம்"],
         "moods": ["day", "night", "morning", "day"], "camera": [530, 900, 1.18],
         "palette": {"sky": "#A3C6A0", "far": "#456951", "ground": "#475C45", "accent": "#75A85E", "detail": "#E7D38B"},
         "character": {"name": "Yazhini", "look": "meera", "x": 310, "y": 1110, "scale": 0.73,
                       "appearance": {"kind": "woman", "skin": "#AA704D", "hair": "#20140F", "shirt": "#5D6F9C", "shirt2": "#D99A57", "pants": "#3D4D4B", "shoe": "#281A13", "headwear": "braid"}}},
    25: {"setting": "cloud_cliff", "effect": "summit_glints", "labels": ["மேக மலை உச்சி", "வானின் சவால்", "உணர்வின் வெற்றி", "உயர்ந்த அமைதி"],
         "moods": ["storm", "night", "morning", "day"], "camera": [555, 880, 1.14],
         "palette": {"sky": "#596E8B", "far": "#6F8291", "ground": "#4B5359", "accent": "#D0B66A", "detail": "#F5E5B3"},
         "character": {"name": "Velan", "look": "arun", "x": 760, "y": 1115, "scale": 0.72,
                       "appearance": {"kind": "man", "skin": "#9E6C4B", "hair": "#211712", "shirt": "#77539A", "shirt2": "#D5B75F", "pants": "#414B5C", "shoe": "#271A12", "headwear": "circlet", "beard": "#211712"}}},
    26: {"setting": "blacksmith_forge", "effect": "forge_sparks", "labels": ["கொல்லர் பட்டறை", "கடினமான இரும்பு", "சூடான உழைப்பு", "உருவான வெற்றி"],
         "moods": ["night", "storm", "day", "night"], "camera": [540, 920, 1.2],
         "palette": {"sky": "#302B35", "far": "#5C4A43", "ground": "#3E3434", "accent": "#C35B35", "detail": "#F2B84A"},
         "character": {"name": "Kotravai", "look": "meera", "x": 315, "y": 1110, "scale": 0.73,
                       "appearance": {"kind": "woman", "skin": "#985E41", "hair": "#19120F", "shirt": "#763E38", "shirt2": "#F1B348", "pants": "#3E3740", "shoe": "#24170F", "headwear": "bandana", "apron": "#51413A"}}},
    27: {"setting": "sensory_garden", "effect": "pollen_orbs", "labels": ["ஐம்புலன் மூலிகைத் தோட்டம்", "ஐந்து உணர்வுகள்", "கவனமான ஆய்வு", "உலகின் நுண்மை"],
         "moods": ["morning", "day", "sepia", "day"], "camera": [555, 900, 1.12],
         "palette": {"sky": "#A4C7A5", "far": "#5E7C4F", "ground": "#516845", "accent": "#DB8F63", "detail": "#EAD58D"},
         "character": {"name": "Thenmozhi", "look": "meera", "x": 770, "y": 1110, "scale": 0.72,
                       "appearance": {"kind": "woman", "skin": "#C18B69", "hair": "#251710", "shirt": "#5E8174", "shirt2": "#DEA75B", "pants": "#4A5150", "shoe": "#2A1B13", "glasses": True}}},
    28: {"setting": "palm_leaf_archive", "effect": "ink_motes", "labels": ["ஓலைச்சுவடி நூலகம்", "வெறும் புகழ்ச்சி", "உண்மையின் எழுத்து", "நிலைக்கும் சொல்"],
         "moods": ["night", "sepia", "morning", "day"], "camera": [530, 930, 1.16],
         "palette": {"sky": "#493B39", "far": "#73563F", "ground": "#514033", "accent": "#BA8E55", "detail": "#E8D3A5"},
         "character": {"name": "Ezhil", "look": "thatha", "x": 310, "y": 1110, "scale": 0.72,
                       "appearance": {"kind": "elder", "skin": "#996647", "hair": "#E8E2D6", "shirt": "#4B6570", "shirt2": "#D5B56E", "pants": "#453A34", "shoe": "#271B13", "beard": "#E8E2D6", "headwear": "none"}}},
    29: {"setting": "storm_watchtower", "effect": "storm_lightning", "labels": ["மலைக் காவல் கோபுரம்", "சீற்ற மேகம்", "அடங்கிய புயல்", "நீதியின் உறுதி"],
         "moods": ["storm", "storm", "night", "morning"], "camera": [545, 890, 1.18],
         "palette": {"sky": "#25334C", "far": "#566171", "ground": "#4D4B4D", "accent": "#A65B49", "detail": "#E5C77C"},
         "character": {"name": "Vetrivel", "look": "arun", "x": 765, "y": 1110, "scale": 0.73,
                       "appearance": {"kind": "man", "skin": "#A06A49", "hair": "#211611", "shirt": "#486277", "shirt2": "#D0A45D", "pants": "#3C4652", "shoe": "#271B13", "headwear": "helmet"}}},
    30: {"setting": "riverbank_rescue", "effect": "river_ripples", "labels": ["ஆற்றங்கரை உயிர்கள்", "சிக்கிய சிற்றுயிர்", "கருணையின் கை", "விடுதலையின் நீர்"],
         "moods": ["day", "storm", "morning", "day"], "camera": [530, 930, 1.13],
         "palette": {"sky": "#A7C7C4", "far": "#648A72", "ground": "#726044", "accent": "#4593A0", "detail": "#EAD18B"},
         "character": {"name": "Iniya", "look": "meera", "x": 310, "y": 1115, "scale": 0.71,
                       "appearance": {"kind": "woman", "skin": "#B47B55", "hair": "#21150F", "shirt": "#B86D53", "shirt2": "#E6C56D", "pants": "#41545A", "shoe": "#2A1A12", "headwear": "braid"}}},
}


def thirukkural_data():
    return json.loads(KATHEESH.read_text(encoding="utf-8"))["Thirukkural"]


def chapter_tamil(n):
    return ("வான் சிறப்பு" if n == 2 else "நீத்தார் பெருமை")


def chapter_ta(n):
    return "இரண்டு" if n == 2 else "மூன்று"


def ta_rows(n, r):
    if n <= 20:
        return [
            {"classic": r["Line1"].split()[0], "spoken": "வானிலிருந்து பெய்யும் மழை", "en": "rain that falls from the sky", "at": r["Line1"].split()[0]},
            {"classic": r["Line2"].split()[0], "spoken": "மழையே உயிர்க்கு அமிர்தம்", "en": "rain itself is ambrosia for life", "at": r["Line2"].split()[0]},
        ]
    words1 = r["Line1"].split()
    words2 = r["Line2"].split()
    return [
        {"classic": words1[0], "spoken": "பண்பு மிக்கவர்", "en": "a person of virtue", "at": words1[0]},
        {"classic": words2[0], "spoken": "வாழ்க்கையின் வழி", "en": "the way of life", "at": words2[0]},
    ]


def validate_visual_profiles():
    expected = set(range(11, 31))
    if set(VISUAL_PROFILES) != expected:
        raise ValueError("Visual profiles must cover exactly Kurals 11–30")
    for field in ("setting", "effect"):
        values = [VISUAL_PROFILES[n][field] for n in sorted(expected)]
        if len(set(values)) != len(expected):
            raise ValueError(f"Every Kural needs a unique visual {field}")
    names = [VISUAL_PROFILES[n]["character"]["name"] for n in sorted(expected)]
    appearances = [json.dumps(VISUAL_PROFILES[n]["character"]["appearance"], sort_keys=True)
                   for n in sorted(expected)]
    if len(set(names)) != len(expected) or len(set(appearances)) != len(expected):
        raise ValueError("Every Kural needs a distinct character identity and appearance")
    if any(len(VISUAL_PROFILES[n]["labels"]) != 4 or len(VISUAL_PROFILES[n]["moods"]) != 4
           for n in expected):
        raise ValueError("Every visual profile needs four story labels and mood beats")


def make_script(r):
    n = int(r["Number"])
    chapter = 2 if n <= 20 else 3
    chapter_name = chapter_tamil(chapter)
    chapter_line = f"அதிகாரம் {chapter_ta(chapter)}, {chapter_name}."
    kural_english = " ".join(r["couplet"].replace("\n", " ").split())
    kural_english = re.sub(r"(?<=[;,.])(?=\S)", " ", kural_english)
    takeaway_en = TAKEAWAY_EN[n]
    story = RAIN_STORIES[n] if n <= 20 else RENUNCIATION_STORIES[n]
    visual_profile = VISUAL_PROFILES[n]
    module = "chapter_vignettes"

    if n <= 20:
        hook, s1, s2, s3, s4, plaque = story
        scene_lines = [
            (s1, "night"),
            (s2, "rise"),
            (s3, "bloom"),
            (s4, "light"),
        ]
    else:
        hook, s1, s2, s3, plaque = story
        scene_lines = [
            (s1, "waiting"),
            (s2, "worry"),
            (s3, "prayer"),
            (plaque, "hope"),
        ]

    story_lines = []
    for i, (text, scene) in enumerate(scene_lines):
        story_lines.append({
            "speaker": "Narrator",
            "ta": text,
            "en": STORY_EN[n][i],
            "style": "clear, warm and visual storytelling",
            "scene": scene,
            "label": visual_profile["labels"][i],
        })

    decode_ta = r["mv"].strip()
    return {
        "schema": "kadhai-paalam-motion/1",
        "story": module,
        "visual_profile": visual_profile,
        "kural": {
            "number": n,
            "section": "அறத்துப்பால்",
            "chapter_number": chapter,
            "chapter": chapter_name,
            "lines": [r["Line1"], r["Line2"]],
            "english": kural_english,
        },
        "brand": {"name": "கதைப் பாலம்", "handle": "@kadhai_paalam"},
        "output_name": f"kural_{n}_motion",
        "target_seconds": [48, 56],
        "voices": {
            "Narrator": "warm modern Tamil storyteller talking to a friend; casual spoken Tamil, lively, natural, never a lecture",
            "VeluThatha": "deep, calm, gentle Tamil grandfather",
        },
        "segments": [
            {"key": "hook", "lines": [{
                "speaker": "Narrator", "ta": hook, "en": HOOK_EN[n],
                "style": "playful, curious and direct", "scene": "hook",
            }]},
            {"key": "kural", "lines": [
                {"speaker": "VeluThatha", "role": "announce", "ta": "இன்றைய திருக்குறள்!", "en": "Today's Thirukkural!", "style": "warm, proud announcement", "pause_after": True},
                {"speaker": "VeluThatha", "role": "chapter", "ta": chapter_line, "en": f"Chapter {chapter}, {CHAPTER_EN[chapter]}.", "style": "clear and warm, naming the chapter", "pause_after": True},
                {"speaker": "VeluThatha", "role": "kural1", "ta": r["Line1"], "en": "", "style": "clear, steady and reverent recitation", "pause_after": True},
                {"speaker": "VeluThatha", "role": "kural2", "ta": r["Line2"], "en": "", "style": "clear, steady and reverent recitation", "pause_after": True},
                {"speaker": "Narrator", "role": "teaser", "ta": "ஒரு சின்னக் கதையில பாப்போமா?", "en": "Shall we see it in a little story?", "style": "bright and inviting"},
            ]},
            {"key": "story", "lines": story_lines, "hold_after": 0.6},
            {"key": "decode", "lines": [
                {"speaker": "Narrator", "ta": decode_ta, "en": r["explanation"], "style": "clear, calm and reflective"},
                {"speaker": "VeluThatha", "role": "takeaway", "ta": plaque, "en": takeaway_en, "style": "warm, memorable"},
            ], "rows": ta_rows(n, r), "plaque": {"ta": plaque, "en": takeaway_en}},
            {"key": "outro", "lines": [
                {"speaker": "Narrator", "role": "punch", "ta": plaque, "en": takeaway_en, "style": "uplifting and decisive"},
                {"speaker": "Narrator", "role": "question", "ta": "உங்கள் வாழ்க்கையில் இது எப்படிப் பயன்படும்? பகிருங்கள்!", "en": "How does this apply to your life? Share below.", "style": "warm and inviting"},
            ]},
        ],
    }


def main():
    validate_visual_profiles()
    records = thirukkural_data()
    MOTION.mkdir(parents=True, exist_ok=True)
    created = []
    for r in records:
        n = int(r["Number"])
        if 11 <= n <= 30:
            script = make_script(r)
            path = MOTION / f"kural_{n}.json"
            path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
            created.append(n)

    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    existing = {int(r["number"]) for r in data}
    for r in records:
        n = int(r["Number"])
        if 11 <= n <= 30 and n not in existing:
            data.append({
                "number": n,
                "section": "அறத்துப்பால்",
                "chapter_number": 2 if n <= 20 else 3,
                "chapter": "வான் சிறப்பு" if n <= 20 else "நீத்தார் பெருமை",
                "line1": r["Line1"],
                "line2": r["Line2"],
                "meaning": r["mv"].strip(),
                "translation": r["explanation"].strip(),
            })
    data.sort(key=lambda r: int(r["number"]))
    SOURCE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Created motion scripts:", ", ".join(map(str, created)))


if __name__ == "__main__":
    main()
