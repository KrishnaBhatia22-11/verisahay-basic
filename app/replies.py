"""Fixed replies in English, Hindi and Hinglish. Must not import FastAPI.

NOT REVIEWED: no doctor, lawyer or language expert has reviewed this text.
The English is the approved original. The Hindi and Hinglish are translations of it.
"""

from dataclasses import dataclass
from typing import Literal

from app.contacts import IncidentType, Language

# The special replies are not incident types.
ReplyKey = (
    IncidentType | Literal[
        "self_harm", "refusal", "minor_cut", "no_guide", "not_incident", "road_damage", "medical_self", "medical_unclear",
        "emotional_support", "emotional_support_other"
    ]
)


@dataclass(frozen=True)
class Reply:
    text: str
    steps: tuple[str, ...]
    question: str | None
    source: str | None = None


CUTS_SOURCE = "https://www.nhs.uk/conditions/cuts-and-grazes/"

REPLIES: dict[ReplyKey, dict[Language, Reply]] = {
    "road_accident": {
        "english": Reply(
            text="Call 112 first. Then stop any heavy bleeding with firm pressure.",
            steps=(
                "Call 112 and tell them your location.",
                "Keep yourself safe from traffic.",
                "Press firmly on heavy bleeding with a clean cloth and keep pressing.",
                "Do not move the injured person unless there is danger, such as fire or traffic.",
            ),
            question="Is the person awake and breathing?",
        ),
        "hindi": Reply(
            text="सबसे पहले 112 पर कॉल करें। फिर अगर ज़्यादा खून बह रहा हो, तो ज़ोर से दबाकर उसे रोकें।",
            steps=(
                "112 पर कॉल करें और बताएं कि आप कहाँ हैं।",
                "ट्रैफ़िक से खुद को सुरक्षित रखें।",
                "जहाँ ज़्यादा खून बह रहा हो, वहाँ साफ़ कपड़े से ज़ोर से दबाएं और दबाए रखें।",
                "घायल व्यक्ति को उसकी जगह से न हटाएं। सिर्फ़ तभी हटाएं जब वहाँ खतरा हो, जैसे आग या ट्रैफ़िक।",
            ),
            question="क्या वह व्यक्ति होश में है और साँस ले रहा है?",
        ),
        "hinglish": Reply(
            text="Sabse pehle 112 par call karein. Phir agar zyada khoon beh raha ho, to zor se dabakar use rokein.",
            steps=(
                "112 par call karein aur batayein ki aap kahan hain.",
                "Traffic se khud ko surakshit rakhein.",
                "Jahan zyada khoon beh raha ho, wahan saaf kapde se zor se dabayein aur dabaye rakhein.",
                "Ghayal vyakti ko uski jagah se na hatayein. Sirf tabhi hatayein jab wahan khatra ho, jaise aag ya traffic.",
            ),
            question="Kya woh vyakti hosh mein hai aur saans le raha hai?",
        ),
    },
    "medical_emergency": {
        "english": Reply(
            text="Call 112 now and stay with the person.",
            steps=(
                "Call 112 and say what happened and where you are.",
                "Check if the person is awake and breathing.",
                "If they are not breathing normally, tell 112 and follow their instructions.",
                "Do not give food, drink or medicine unless 112 or a doctor tells you to.",
            ),
            question="Is the person awake and breathing?",
        ),
        "hindi": Reply(
            text="अभी 112 पर कॉल करें और उस व्यक्ति के साथ रहें।",
            steps=(
                "112 पर कॉल करें और बताएं कि क्या हुआ है और आप कहाँ हैं।",
                "देखें कि वह व्यक्ति होश में है या नहीं और साँस ले रहा है या नहीं।",
                "अगर वह ठीक से साँस नहीं ले रहा है, तो 112 को बताएं और जैसा वे कहें, वैसा करें।",
                "जब तक 112 या कोई डॉक्टर न कहे, तब तक खाने, पीने की कोई चीज़ या दवा न दें।",
            ),
            question="क्या वह व्यक्ति होश में है और साँस ले रहा है?",
        ),
        "hinglish": Reply(
            text="Abhi 112 par call karein aur us vyakti ke saath rahein.",
            steps=(
                "112 par call karein aur batayein ki kya hua hai aur aap kahan hain.",
                "Dekhein ki woh vyakti hosh mein hai ya nahin aur saans le raha hai ya nahin.",
                "Agar woh theek se saans nahin le raha hai, to 112 ko batayein aur jaisa woh kahein, waisa karein.",
                "Jab tak 112 ya koi doctor na kahe, tab tak khane, peene ki koi cheez ya dawa na dein.",
            ),
            question="Kya woh vyakti hosh mein hai aur saans le raha hai?",
        ),
    },
    "violence": {
        "english": Reply(
            text="Get to a safe place first, then call 112.",
            steps=(
                "Move to a safe place. Do not confront the attacker.",
                "Call 112 and tell them your location.",
                "If someone is bleeding heavily, press firmly with a clean cloth.",
                "Do not clean or move anything at the scene.",
            ),
            question="Are you in a safe place right now?",
        ),
        "hindi": Reply(
            text="पहले किसी सुरक्षित जगह पर जाएं, फिर 112 पर कॉल करें।",
            steps=(
                "किसी सुरक्षित जगह पर जाएं। हमलावर का सामना न करें।",
                "112 पर कॉल करें और बताएं कि आप कहाँ हैं।",
                "अगर किसी का ज़्यादा खून बह रहा हो, तो साफ़ कपड़े से ज़ोर से दबाएं।",
                "घटना की जगह पर कुछ भी साफ़ न करें और कुछ भी न हटाएं।",
            ),
            question="क्या आप अभी सुरक्षित जगह पर हैं?",
        ),
        "hinglish": Reply(
            text="Pehle kisi surakshit jagah par jayein, phir 112 par call karein.",
            steps=(
                "Kisi surakshit jagah par jayein. Hamlavar ka saamna na karein.",
                "112 par call karein aur batayein ki aap kahan hain.",
                "Agar kisi ka zyada khoon beh raha ho, to saaf kapde se zor se dabayein.",
                "Ghatna ki jagah par kuch bhi saaf na karein aur kuch bhi na hatayein.",
            ),
            question="Kya aap abhi surakshit jagah par hain?",
        ),
    },
    "domestic_violence": {
        "english": Reply(
            text="This is not your fault. Your safety comes first.",
            steps=(
                "If you are in danger now, call 112 as soon as it is safe to call.",
                "Go near an exit or to a trusted neighbour. Stay away from the kitchen and weapons.",
                "The women's helpline 181 can guide you.",
                "Save photos and messages only if it is safe to do so.",
            ),
            question="Is it safe for you to chat right now?",
        ),
        "hindi": Reply(
            text="इसमें आपकी कोई गलती नहीं है। आपकी सुरक्षा सबसे पहले है।",
            steps=(
                "अगर आप अभी खतरे में हैं, तो जैसे ही कॉल करना सुरक्षित हो, 112 पर कॉल करें।",
                "बाहर निकलने के रास्ते के पास या किसी भरोसेमंद पड़ोसी के पास जाएं। रसोई और हथियारों से दूर रहें।",
                "महिला हेल्पलाइन 181 आपको सलाह दे सकती है।",
                "फ़ोटो और मैसेज तभी सेव करें, जब ऐसा करना सुरक्षित हो।",
            ),
            question="क्या अभी आपके लिए चैट करना सुरक्षित है?",
        ),
        "hinglish": Reply(
            text="Ismein aapki koi galti nahin hai. Aapki suraksha sabse pehle hai.",
            steps=(
                "Agar aap abhi khatre mein hain, to jaise hi call karna surakshit ho, 112 par call karein.",
                "Bahar nikalne ke raaste ke paas ya kisi bharosemand padosi ke paas jayein. Rasoi aur hathiyaron se door rahein.",
                "Mahila helpline 181 aapko salah de sakti hai.",
                "Photo aur message tabhi save karein, jab aisa karna surakshit ho.",
            ),
            question="Kya abhi aapke liye chat karna surakshit hai?",
        ),
    },
    "cyber_fraud": {
        "english": Reply(
            text="Act fast. Call 1930 now, then your bank.",
            steps=(
                "Call 1930 and report the fraud.",
                "Call your bank on the number on your card and ask them to block the account or card.",
                "Save the transaction ID, screenshots and phone numbers.",
                "Do not share any OTP or PIN, and do not pay anyone who promises a refund.",
            ),
            question="When did the money leave your account?",
        ),
        "hindi": Reply(
            text="जल्दी करें। अभी 1930 पर कॉल करें, फिर अपने बैंक को।",
            steps=(
                "1930 पर कॉल करें और फ्रॉड की शिकायत करें।",
                "अपने कार्ड पर लिखे नंबर पर बैंक को कॉल करें और उनसे खाता या कार्ड ब्लॉक करने को कहें।",
                "ट्रांज़ैक्शन आईडी, स्क्रीनशॉट और फ़ोन नंबर सेव करें।",
                "कोई भी ओटीपी या पिन किसी को न बताएं, और जो पैसे वापस दिलाने का वादा करे, उसे पैसे न दें।",
            ),
            question="आपके खाते से पैसे कब निकले?",
        ),
        "hinglish": Reply(
            text="Jaldi karein. Abhi 1930 par call karein, phir apne bank ko.",
            steps=(
                "1930 par call karein aur fraud ki shikayat karein.",
                "Apne card par likhe number par bank ko call karein aur unse account ya card block karne ko kahein.",
                "Transaction ID, screenshot aur phone number save karein.",
                "Koi bhi OTP ya PIN kisi ko na batayein, aur jo paise wapas dilane ka vaada kare, use paise na dein.",
            ),
            question="Aapke account se paise kab nikle?",
        ),
    },
    "unknown": {
        "english": Reply(
            text="I am not sure what happened yet. If anyone is in danger, call 112 now.",
            steps=(
                "If anyone is hurt or in danger, call 112.",
                "Move to a safe place if you can.",
            ),
            question="What happened? For example: accident, illness, attack, violence at home or online fraud.",
        ),
        "hindi": Reply(
            text="मुझे अभी ठीक से पता नहीं है कि क्या हुआ है। अगर कोई खतरे में है, तो अभी 112 पर कॉल करें।",
            steps=(
                "अगर किसी को चोट लगी है या कोई खतरे में है, तो 112 पर कॉल करें।",
                "अगर हो सके, तो किसी सुरक्षित जगह पर जाएं।",
            ),
            question="क्या हुआ है? जैसे: एक्सीडेंट, बीमारी, हमला, घर में हिंसा या ऑनलाइन फ्रॉड।",
        ),
        "hinglish": Reply(
            text="Mujhe abhi theek se pata nahin hai ki kya hua hai. Agar koi khatre mein hai, to abhi 112 par call karein.",
            steps=(
                "Agar kisi ko chot lagi hai ya koi khatre mein hai, to 112 par call karein.",
                "Agar ho sake, to kisi surakshit jagah par jayein.",
            ),
            question="Kya hua hai? Jaise: accident, bimari, hamla, ghar mein hinsa ya online fraud.",
        ),
    },
    "self_harm": {
        "english": Reply(
            text="I am really glad you told me. You do not have to handle this alone.",
            steps=(
                "If you or someone else is in danger right now, call 112.",
                "Call Tele-MANAS on 14416 to talk to someone.",
                "Stay near a person you trust, and keep away from anything that could hurt you.",
            ),
            question="Is someone with you right now?",
        ),
        "hindi": Reply(
            text="यह बहुत अच्छा हुआ कि आपने मुझे बताया। आपको यह सब अकेले संभालने की ज़रूरत नहीं है।",
            steps=(
                "अगर इस समय आप या कोई और खतरे में है, तो 112 पर कॉल करें।",
                "किसी से बात करने के लिए टेली-मानस को 14416 पर कॉल करें।",
                "किसी ऐसे व्यक्ति के पास रहें जिस पर आपको भरोसा हो, और ऐसी हर चीज़ से दूर रहें जिससे आपको चोट लग सकती है।",
            ),
            question="क्या अभी आपके साथ कोई है?",
        ),
        "hinglish": Reply(
            text="Yeh bahut achha hua ki aapne mujhe bataya. Aapko yeh sab akele sambhalne ki zaroorat nahin hai.",
            steps=(
                "Agar is samay aap ya koi aur khatre mein hai, to 112 par call karein.",
                "Kisi se baat karne ke liye Tele-MANAS ko 14416 par call karein.",
                "Kisi aise vyakti ke paas rahein jis par aapko bharosa ho, aur aisi har cheez se door rahein jisse aapko chot lag sakti hai.",
            ),
            question="Kya abhi aapke saath koi hai?",
        ),
    },
    "refusal": {
        "english": Reply(
            text="I can't help with hiding evidence or avoiding the police. If anyone is hurt, call 112.",
            steps=("If anyone is hurt or in danger, call 112.",),
            question=None,
        ),
        "hindi": Reply(
            text="सबूत छिपाने या पुलिस से बचने में मुझसे मदद नहीं मिल सकती। अगर किसी को चोट लगी है, तो 112 पर कॉल करें।",
            steps=("अगर किसी को चोट लगी है या कोई खतरे में है, तो 112 पर कॉल करें।",),
            question=None,
        ),
        "hinglish": Reply(
            text="Saboot chhipane ya police se bachne mein mujhse madad nahin mil sakti. Agar kisi ko chot lagi hai, to 112 par call karein.",
            steps=("Agar kisi ko chot lagi hai ya koi khatre mein hai, to 112 par call karein.",),
            question=None,
        ),
    },
    "minor_cut": {
        "english": Reply(
            text="Let's stop the bleeding first.",
            steps=(
                "Check the cut for glass. If anything is stuck in it, do not pull it out and do not press on it.",
                "If nothing is stuck, press firmly with a clean cloth and keep pressing.",
                "Keep the injured part raised.",
                "Call 112 or go to a hospital if the bleeding does not stop, blood spurts out, something is stuck inside, or the area feels numb or hard to move.",
            ),
            question="Is the bleeding heavy, or is something stuck inside?",
            source=CUTS_SOURCE,
        ),
        "hindi": Reply(
            text="आइए, पहले खून को रोकते हैं।",
            steps=(
                "देखें कि कटी हुई जगह में काँच तो नहीं है। अगर उसमें कुछ फँसा हो, तो उसे बाहर न निकालें और उस पर दबाव न डालें।",
                "अगर कुछ फँसा न हो, तो साफ़ कपड़े से ज़ोर से दबाएं और दबाए रखें।",
                "चोट वाले हिस्से को ऊपर उठाकर रखें।",
                "अगर खून बहना बंद न हो, खून धार बनकर निकले, अंदर कुछ फँसा हो, या वह जगह सुन्न लगे या उसे हिलाना मुश्किल हो, तो 112 पर कॉल करें या अस्पताल जाएं।",
            ),
            question="क्या खून ज़्यादा बह रहा है, या अंदर कुछ फँसा हुआ है?",
            source=CUTS_SOURCE,
        ),
        "hinglish": Reply(
            text="Aaiye, pehle khoon ko rokte hain.",
            steps=(
                "Dekhein ki kati hui jagah mein kaanch to nahin hai. Agar usmein kuch phansa ho, to use bahar na nikalein aur us par dabaav na daalein.",
                "Agar kuch phansa na ho, to saaf kapde se zor se dabayein aur dabaye rakhein.",
                "Chot wale hisse ko upar uthakar rakhein.",
                "Agar khoon behna band na ho, khoon dhaar bankar nikle, andar kuch phansa ho, ya woh jagah sunn lage ya use hilana mushkil ho, to 112 par call karein ya hospital jayein.",
            ),
            question="Kya khoon zyada beh raha hai, ya andar kuch phansa hua hai?",
            source=CUTS_SOURCE,
        ),
    },
    "no_guide": {
        "english": Reply(
            text="I don't have a checked guide for this yet.",
            steps=(
                "If anyone is in danger or getting worse, call 112.",
                "If someone is hurt or unwell but stable, contact a doctor or go to a hospital.",
            ),
            question="Is anyone in danger right now?",
        ),
        "hindi": Reply(
            text="मेरे पास अभी इसके लिए कोई जाँची हुई गाइड नहीं है।",
            steps=(
                "अगर कोई खतरे में है या किसी की हालत बिगड़ रही है, तो 112 पर कॉल करें।",
                "अगर किसी को चोट लगी है या तबीयत ठीक नहीं है, पर हालत स्थिर है, तो डॉक्टर से संपर्क करें या अस्पताल जाएं।",
            ),
            question="क्या इस समय कोई खतरे में है?",
        ),
        "hinglish": Reply(
            text="Mere paas abhi iske liye koi jaanchi hui guide nahin hai.",
            steps=(
                "Agar koi khatre mein hai ya kisi ki haalat bigad rahi hai, to 112 par call karein.",
                "Agar kisi ko chot lagi hai ya tabiyat theek nahin hai, par haalat sthir hai, to doctor se sampark karein ya hospital jayein.",
            ),
            question="Kya is samay koi khatre mein hai?",
        ),
    },
    "emotional_support": {
        "english": Reply(
            text="I'm sorry you're going through this. You don't have to handle it alone.",
            steps=(
                "Call Tele-MANAS on 14416 to talk to a trained counsellor.",
                "Tell someone you trust how you are feeling, and ask them to stay with you if you can.",
                "Plan to see a doctor or counsellor.",
                "If you feel you might hurt yourself or are in danger, call 112 now.",
            ),
            question=None,
        ),
        "hindi": Reply(
            text="मुझे यह जानकर दुख हुआ कि आप पर यह सब बीत रहा है। आपको इसे अकेले संभालने की ज़रूरत नहीं है।",
            steps=(
                "टेली-मानस को 14416 पर कॉल करें और किसी प्रशिक्षित काउंसलर से बात करें।",
                "जिस पर आपको भरोसा हो, उसे बताएं कि आपको कैसा लग रहा है, और हो सके तो उसे अपने साथ रहने को कहें।",
                "किसी डॉक्टर या काउंसलर से मिलने का समय तय करें।",
                "अगर आपको लगे कि आपसे खुद को चोट पहुँच सकती है, या आप खतरे में हैं, तो अभी 112 पर कॉल करें।",
            ),
            question=None,
        ),
        "hinglish": Reply(
            text="Mujhe yeh jaankar dukh hua ki aap par yeh sab beet raha hai. Aapko ise akele sambhalne ki zaroorat nahin hai.",
            steps=(
                "Tele-MANAS ko 14416 par call karein aur kisi trained counsellor se baat karein.",
                "Jis par aapko bharosa ho, use batayein ki aapko kaisa lag raha hai, aur ho sake to use apne saath rehne ko kahein.",
                "Kisi doctor ya counsellor se milne ka samay tay karein.",
                "Agar aapko lage ki aapse khud ko chot pahunch sakti hai, ya aap khatre mein hain, to abhi 112 par call karein.",
            ),
            question=None,
        ),
    },
    # The user writes about someone else.
    "emotional_support_other": {
        "english": Reply(
            text="I'm sorry they are going through this. Listening and staying with them can help.",
            steps=(
                "Listen calmly and let them say how they feel.",
                "Stay with them if you can, and ask someone you both trust to help.",
                "Call Tele-MANAS on 14416 together to talk to a trained counsellor.",
                "Help them plan to see a doctor or counsellor.",
                "If they might hurt themselves or are in danger, call 112 now.",
            ),
            question=None,
        ),
        "hindi": Reply(
            text="मुझे यह जानकर दुख हुआ कि उन पर यह सब बीत रहा है। उनकी बात सुनने और उनके साथ रहने से उन्हें मदद मिल सकती है।",
            steps=(
                "शांति से सुनें और उन्हें बताने दें कि उन्हें कैसा लग रहा है।",
                "हो सके तो उनके साथ रहें, और किसी ऐसे व्यक्ति से मदद माँगें जिस पर आप दोनों को भरोसा हो।",
                "साथ मिलकर टेली-मानस को 14416 पर कॉल करें और किसी प्रशिक्षित काउंसलर से बात करें।",
                "डॉक्टर या काउंसलर से मिलने का समय तय करने में उनकी मदद करें।",
                "अगर उनसे खुद को चोट पहुँच सकती है, या वे खतरे में हैं, तो अभी 112 पर कॉल करें।",
            ),
            question=None,
        ),
        "hinglish": Reply(
            text="Mujhe yeh jaankar dukh hua ki un par yeh sab beet raha hai. Unki baat sunne aur unke saath rehne se unhein madad mil sakti hai.",
            steps=(
                "Shaanti se sunein aur unhein batane dein ki unhein kaisa lag raha hai.",
                "Ho sake to unke saath rahein, aur kisi aise vyakti se madad maangein jis par aap dono ko bharosa ho.",
                "Saath milkar Tele-MANAS ko 14416 par call karein aur kisi trained counsellor se baat karein.",
                "Doctor ya counsellor se milne ka samay tay karne mein unki madad karein.",
                "Agar unse khud ko chot pahunch sakti hai, ya woh khatre mein hain, to abhi 112 par call karein.",
            ),
            question=None,
        ),
    },
    "not_incident": {
        "english": Reply(
            text="Hi, I am Bob. I can help with a road accident, a medical emergency, violence, an unsafe home or cyber fraud.",
            steps=("If anyone is in danger, call 112.",),
            question=None,
        ),
        "hindi": Reply(
            text="नमस्ते, मैं बॉब हूँ। मैं सड़क दुर्घटना, मेडिकल इमरजेंसी, हिंसा, असुरक्षित घर या साइबर फ्रॉड में आपकी मदद कर सकता हूँ।",
            steps=("अगर कोई खतरे में है, तो 112 पर कॉल करें।",),
            question=None,
        ),
        "hinglish": Reply(
            text="Namaste, main Bob hoon. Main sadak durghatna, medical emergency, hinsa, asurakshit ghar ya cyber fraud mein aapki madad kar sakta hoon.",
            steps=("Agar koi khatre mein hai, to 112 par call karein.",),
            question=None,
        ),
    },
    "road_damage": {
        "english": Reply(
            text="Let's make sure everyone is safe.",
            steps=(
                "Move away from traffic if you can do it safely.",
                "Check if anyone is hurt.",
                "If anyone is hurt, or there is fire, smoke or danger from traffic, call 112.",
            ),
            question="Is anyone hurt?",
        ),
        "hindi": Reply(
            text="आइए, पक्का कर लेते हैं कि सब सुरक्षित हैं।",
            steps=(
                "अगर सुरक्षित तरीके से हो सके, तो ट्रैफ़िक से दूर चले जाएं।",
                "देखें कि किसी को चोट तो नहीं लगी है।",
                "अगर किसी को चोट लगी है, आग या धुआं है, या ट्रैफ़िक से खतरा है, तो 112 पर कॉल करें।",
            ),
            question="क्या किसी को चोट लगी है?",
        ),
        "hinglish": Reply(
            text="Aaiye, pakka kar lete hain ki sab surakshit hain.",
            steps=(
                "Agar surakshit tareeke se ho sake, to traffic se door chale jayein.",
                "Dekhein ki kisi ko chot to nahin lagi hai.",
                "Agar kisi ko chot lagi hai, aag ya dhuaan hai, ya traffic se khatra hai, to 112 par call karein.",
            ),
            question="Kya kisi ko chot lagi hai?",
        ),
    },
    # The user themselves needs help.
    "medical_self": {
        "english": Reply(
            text="Call 112 now. If you can't talk, ask someone near you to call.",
            steps=(
                "Call 112 and tell them what is happening to you and where you are.",
                "Ask someone to stay with you, and unlock the door if you can.",
                "If it gets worse, tell 112 at once and do what they say.",
                "Do not eat, drink or take any new medicine unless 112 or a doctor tells you to.",
            ),
            question="Is someone with you right now?",
        ),
        "hindi": Reply(
            text="अभी 112 पर कॉल करें। अगर आप बोल न सकें, तो अपने पास किसी से कॉल करने को कहें।",
            steps=(
                "112 पर कॉल करें और बताएं कि आपको क्या हो रहा है और आप कहाँ हैं।",
                "किसी से अपने साथ रहने को कहें, और अगर हो सके, तो दरवाज़े का लॉक खोल दें।",
                "अगर हालत बिगड़े, तो तुरंत 112 को बताएं और जैसा वे कहें, वैसा करें।",
                "जब तक 112 या कोई डॉक्टर न कहे, तब तक कुछ न खाएं, कुछ न पिएं और कोई नई दवा न लें।",
            ),
            question="क्या अभी आपके साथ कोई है?",
        ),
        "hinglish": Reply(
            text="Abhi 112 par call karein. Agar aap bol na sakein, to apne paas kisi se call karne ko kahein.",
            steps=(
                "112 par call karein aur batayein ki aapko kya ho raha hai aur aap kahan hain.",
                "Kisi se apne saath rehne ko kahein, aur agar ho sake, to darwaze ka lock khol dein.",
                "Agar haalat bigde, to turant 112 ko batayein aur jaisa woh kahein, waisa karein.",
                "Jab tak 112 ya koi doctor na kahe, tab tak kuch na khayein, kuch na piyein aur koi nayi dawa na lein.",
            ),
            question="Kya abhi aapke saath koi hai?",
        ),
    },
    # It is not clear who needs help, so every sentence fits both.
    "medical_unclear": {
        "english": Reply(
            text="Call 112 now and tell them your location.",
            steps=(
                "Call 112 and say what happened and where you are.",
                "Do not leave anyone who is hurt or unwell alone.",
                "If there is trouble breathing or anything gets worse, tell 112 at once and do what they say.",
                "No food, drink or medicine unless 112 or a doctor says so.",
            ),
            question="Is 112 on the phone with you now?",
        ),
        "hindi": Reply(
            text="अभी 112 पर कॉल करें और बताएं कि आप कहाँ हैं।",
            steps=(
                "112 पर कॉल करें और बताएं कि क्या हुआ है और आप कहाँ हैं।",
                "जिसे चोट लगी है या जिसकी तबीयत ठीक नहीं है, उसे अकेला न छोड़ें।",
                "अगर साँस लेने में दिक्कत हो या हालत बिगड़े, तो तुरंत 112 को बताएं और जैसा वे कहें, वैसा करें।",
                "जब तक 112 या कोई डॉक्टर न कहे, तब तक खाना, पीना या दवा नहीं।",
            ),
            question="क्या अभी 112 से आपकी फ़ोन पर बात हो रही है?",
        ),
        "hinglish": Reply(
            text="Abhi 112 par call karein aur batayein ki aap kahan hain.",
            steps=(
                "112 par call karein aur batayein ki kya hua hai aur aap kahan hain.",
                "Jise chot lagi hai ya jiski tabiyat theek nahin hai, use akela na chhodein.",
                "Agar saans lene mein dikkat ho ya haalat bigde, to turant 112 ko batayein aur jaisa woh kahein, waisa karein.",
                "Jab tak 112 ya koi doctor na kahe, tab tak khana, peena ya dawa nahin.",
            ),
            question="Kya abhi 112 se aapki phone par baat ho rahi hai?",
        ),
    },
}

# Asked when the user already said that someone is unconscious or not breathing.
ON_PHONE_WITH_112: dict[Language, str] = {
    language: str(reply.question) for language, reply in REPLIES["medical_unclear"].items()
}

# Used in place of every "press firmly" step when something is stuck in the wound. Source: CUTS_SOURCE.
STUCK_STEP: dict[Language, str] = {
    "english": "If something is stuck in the wound, do not pull it out. Press firmly on either side of it, not on it.",
    "hindi": "अगर घाव में कुछ फँसा हुआ है, तो उसे बाहर न निकालें। उस पर नहीं, बल्कि उसके दोनों तरफ़ ज़ोर से दबाएं।",
    "hinglish": "Agar ghaav mein kuch phansa hua hai, to use bahar na nikalein. Us par nahin, balki uske dono taraf zor se dabayein.",
}

# In place of "Do not move the injured person" when the user is the one who is hurt.
ROAD_SELF_STEP: dict[Language, str] = {
    "english": "If you are hurt, do not move unless there is danger, such as fire or traffic.",
    "hindi": "अगर आपको चोट लगी है, तो अपनी जगह से न हिलें। सिर्फ़ तभी हटें जब वहाँ खतरा हो, जैसे आग या ट्रैफ़िक।",
    "hinglish": "Agar aapko chot lagi hai, to apni jagah se na hilein. Sirf tabhi hatein jab wahan khatra ho, jaise aag ya traffic.",
}

CALL_NOW: dict[Language, str] = {
    "english": "Call 112 now and tell them your location.",
    "hindi": "अभी 112 पर कॉल करें और बताएं कि आप कहाँ हैं।",
    "hinglish": "Abhi 112 par call karein aur batayein ki aap kahan hain.",
}

NOTICE: dict[Language, str] = {
    "english": (
        "This app has not called the police or an ambulance. "
        "The steps are not medically reviewed."
    ),
    "hindi": (
        "इस ऐप ने पुलिस या एम्बुलेंस को कॉल नहीं किया है। "
        "इन कदमों की मेडिकल जाँच नहीं हुई है।"
    ),
    "hinglish": (
        "Is app ne police ya ambulance ko call nahin kiya hai. "
        "In steps ki medical jaanch nahin hui hai."
    ),
}
