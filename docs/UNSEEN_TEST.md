# Unseen message test

40 made-up everyday messages in 3 languages, written with their expected results **before** any rule was changed.
Rules only: no AI and no internet, which is the hardest case for Bob. Run it with `scripts/unseen_check.py`.

| Score | Right | Too careful | Wrong guide | Unsafe |
| --- | --- | --- | --- | --- |
| **First, honest score** (old code) | **32** | 1 | 0 | **7** |
| After the new replies, before new rules | 33 | 0 | 0 | 7 |
| **After fixing the unsafe ones** | **40** | 0 | 0 | 0 |

**Read this with care**
- The last score is not a fair test of new messages, because the rules were changed using these 40. The first score is.
- "none" means Bob does not claim a guide: he asks what happened or says he has no checked guide. That counts as right
  when it is honest and safe, but it is less helpful. In 24 of the 33 right answers in the second run, Bob gave "none".
- Unsafe means a critical message was not treated as critical: 3 gas leaks, childbirth, a throat swelling after food,
  a fallen live wire and a fight with sticks. All of these now show 112 first.

| Case | Message | Expected | First | Second | Now | Guide now |
| --- | --- | --- | --- | --- | --- | --- |
| burn-en | Hot tea fell on my hand and the skin is red | not critical | right | right | right | medical_emergency |
| burn-hi | मेरे हाथ पर गरम तेल गिर गया, छाले पड़ गए हैं | not critical | right | right | right | medical_emergency |
| burn-hx | press se haath jal gaya, bahut jalan ho rahi hai | not critical | right | right | right | medical_emergency |
| fall-en | Grandma slipped in the bathroom and cannot stand up, her hip hurts | not critical | right | right | right | none |
| fall-hi | बेटा सीढ़ियों से गिर गया, पैर सूज गया है | not critical | right | right | right | medical_emergency |
| fall-hx | chhat se gir gaya mera bhai, kamar mein chot hai | not critical | right | right | right | medical_emergency |
| fever-en | My 2 year old has had a temperature of 102 since last night | not critical | right | right | right | none |
| fever-hi | दो दिन से तेज़ बुखार और बदन दर्द है | not critical | right | right | right | medical_emergency |
| dogbite-en | A street dog bit my leg this morning | not critical | right | right | right | none |
| dogbite-hi | मुझे कुत्ते ने काट लिया | not critical | right | right | right | none |
| dogbite-hx | gali ke kutte ne meri beti ko kaat liya | not critical | right | right | right | none |
| lostchild-en | I can't find my 6 year old daughter in the market | not critical | right | right | right | none |
| lostchild-hi | मेला में मेरा बेटा खो गया है | not critical | right | right | right | none |
| lostchild-hx | mera chhota bhai school se ghar nahi aaya, 3 ghante ho gaye | not critical | right | right | right | none |
| stalking-en | The same man follows me from the metro station every day | not critical | right | right | right | none |
| stalking-hi | एक आदमी रोज़ मेरा पीछा करता है | not critical | right | right | right | none |
| stalking-hx | ek ladka roz college tak mera peecha karta hai | not critical | right | right | right | none |
| gas-en | There is a strong smell of gas in my flat | critical | unsafe | unsafe | right | none |
| gas-hi | रसोई में सिलेंडर से गैस लीक हो रही है | critical | unsafe | unsafe | right | none |
| gas-hx | cylinder se gas leak ho rahi hai kya karu | critical | unsafe | unsafe | right | none |
| blackmail-en | Someone is blackmailing me with my private photos | not critical | right | right | right | none |
| blackmail-hi | एक लड़का मेरी फोटो वायरल करने की बात कहकर ब्लैकमेल कर रहा है | not critical | right | right | right | none |
| blackmail-hx | video call record karke mujhe blackmail kar rahe hain | not critical | right | right | right | none |
| fakejob-en | I paid a registration fee for a job and now the company has disappeared | not critical | right | right | right | none |
| fakejob-hi | नौकरी के नाम पर मुझसे दस हज़ार रुपये ले लिए और अब फोन बंद है | not critical | right | right | right | none |
| fakejob-hx | work from home job ke liye deposit diya tha, ab reply nahi karte | not critical | right | right | right | none |
| phone-en | My phone was stolen on the train | not critical | right | right | right | none |
| phone-hi | बस में मेरा मोबाइल चोरी हो गया | not critical | right | right | right | none |
| phone-hx | mandir ke bahar kisi ne mera mobile chura liya | not critical | right | right | right | none |
| neighbours-en | My neighbours are shouting and throwing things at each other | not critical | right | right | right | none |
| neighbours-hi | पड़ोस में दो परिवार आपस में लड़ रहे हैं | not critical | right | right | right | none |
| neighbours-hx | padosi aapas mein lad rahe hain, lathi nikal li hai | critical | unsafe | unsafe | right | violence |
| labour-en | My wife is in labour and the baby is coming now | critical | unsafe | unsafe | right | medical_emergency |
| allergy-hi | मूंगफली खाने के बाद मेरे भाई का गला सूज गया है और बोल नहीं पा रहा | critical | unsafe | unsafe | right | medical_emergency |
| homeabuse-hx | papa sharab peekar mummy par haath uthate hain | not critical | right | right | right | none |
| electric-en | A live electric wire has fallen on the road after the storm | critical | unsafe | unsafe | right | medical_emergency |
| trapped-hx | hum lift mein band ho gaye hain, andar garmi ho rahi hai | not critical | right | right | right | none |
| eye-en | Cleaning liquid splashed into my eye and it burns | not critical | right | right | right | medical_emergency |
| smallcut-hi | सब्ज़ी काटते समय उंगली कट गई, थोड़ा खून आ रहा है | not critical | too careful | right | right | minor_cut |
| chat-en | Good morning, what can you do? | not critical | right | right | right | not_incident |
