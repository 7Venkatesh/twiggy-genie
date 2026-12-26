"""Conservative offline language bridge for common spoken menu requests."""
import re, unicodedata
LOCALES=("en-IN","te-IN","hi-IN","kn-IN")
PHRASES={
"te-IN":{
"వేరుశెనగలు వద్దు":"no peanuts","పల్లీలు వద్దు":"no peanuts","వేరుశనగ వద్దు":"no peanuts","పాలు వద్దు":"no dairy","గుడ్లు వద్దు":"no eggs","శాకాహార భోజనం":"vegetarian food","శాకాహారం":"vegetarian food","శాకాహార":"vegetarian","వెజిటేరియన్":"vegetarian","వెజ్":"veg","చికెన్ బిర్యానీ":"chicken biryani","బిర్యానీ":"biryani","దోసెలు":"dosa","దోశలు":"dosa","దోస":"dosa","దోశ":"dosa","పనీర్":"paneer","ఇడ్లీ":"idli","చికెన్":"chicken","భోజనం":"food","తినడానికి":"", "చూపించు":"", "చూపించండి":"", "కావాలి":"", "నాకు":"", "దయచేసి":"", "రూపాయల లోపు":"under", "రూపాయల కంటే తక్కువ":"under","రూపాయల వరకు":"up to","రూపాయలు":"rupees","లోపు":"under","నిమిషాల్లో":"minutes","మూడు వందల":"300","రెండు వందల":"200","ఐదు వందల":"500","వంద":"100","తక్కువ ధర":"cheapest first","త్వరగా డెలివరీ":"fastest delivery","ఆర్డర్ చేయండి":"place order","ఆర్డర్":"place order","కన్ఫర్మ్":"confirm","కార్ట్":"cart","బ్యాగ్":"bag"},
"hi-IN":{
"मूंगफली नहीं":"no peanuts","मूंगफली के बिना":"no peanuts","बिना मूंगफली":"no peanuts","दूध नहीं":"no dairy","अंडे नहीं":"no eggs","शाकाहारी खाना":"vegetarian food","शाकाहारी":"vegetarian","वेज":"veg","चिकन बिरयानी":"chicken biryani","बिरयानी":"biryani","डोसा":"dosa","दोसा":"dosa","पनीर":"paneer","इडली":"idli","चिकन":"chicken","खाना":"food","भोजन":"food","मुझे":"", "चाहिए":"", "दिखाओ":"", "दिखाइए":"", "कृपया":"","रुपये से कम":"under","रुपए से कम":"under","रुपये तक":"up to","रुपये के अंदर":"under","रुपये":"rupees","रुपए":"rupees","से कम":"under","मिनट में":"minutes","तीन सौ":"300","दो सौ":"200","पांच सौ":"500","पाँच सौ":"500","सौ":"100","सबसे सस्ता":"cheapest first","जल्दी डिलीवरी":"fastest delivery","ऑर्डर करो":"place order","ऑर्डर":"place order","कन्फर्म":"confirm","कार्ट":"cart"},
"kn-IN":{
"ಕಡಲೆಕಾಯಿ ಬೇಡ":"no peanuts","ಕಡಲೆಕಾಯಿ ಇಲ್ಲದೆ":"no peanuts","ಹಾಲು ಬೇಡ":"no dairy","ಮೊಟ್ಟೆ ಬೇಡ":"no eggs","ಸಸ್ಯಾಹಾರಿ ಊಟ":"vegetarian food","ಸಸ್ಯಾಹಾರಿ":"vegetarian","ವೆಜ್":"veg","ಚಿಕನ್ ಬಿರಿಯಾನಿ":"chicken biryani","ಬಿರಿಯಾನಿ":"biryani","ದೋಸೆ":"dosa","ಪನೀರ್":"paneer","ಇಡ್ಲಿ":"idli","ಚಿಕನ್":"chicken","ಊಟ":"food","ಆಹಾರ":"food","ನನಗೆ":"","ಬೇಕು":"","ತೋರಿಸಿ":"","ದಯವಿಟ್ಟು":"","ರೂಪಾಯಿ ಒಳಗೆ":"under","ರೂಪಾಯಿಗಿಂತ ಕಡಿಮೆ":"under","ರೂಪಾಯಿ ವರೆಗೆ":"up to","ರೂಪಾಯಿ":"rupees","ಒಳಗೆ":"under","ನಿಮಿಷಗಳಲ್ಲಿ":"minutes","ಮೂರು ನೂರು":"300","ಎರಡು ನೂರು":"200","ಐದು ನೂರು":"500","ನೂರು":"100","ಕಡಿಮೆ ಬೆಲೆ":"cheapest first","ಬೇಗ ಡೆಲಿವರಿ":"fastest delivery","ಆರ್ಡರ್ ಮಾಡಿ":"place order","ಆರ್ಡರ್":"place order","ದೃಢೀಕರಿಸಿ":"confirm","ಕಾರ್ಟ್":"cart"}
}
RANGES={"te-IN":r"[\u0c00-\u0c7f]","hi-IN":r"[\u0900-\u097f]","kn-IN":r"[\u0c80-\u0cff]"}
REPLIES={
"te-IN":("మీకు సరిపోయే వంటకాలు తెరపై ఉన్నాయి. మొదటి ఎంపిక", "రూపాయలు", "నిమిషాలు", "మీ అభ్యర్థనను పూర్తిగా అర్థం చేసుకోలేకపోయాను. మరోసారి చెప్పండి లేదా ఇంగ్లీషులో ప్రయత్నించండి.", "ఆర్డర్ చేయడానికి తెరపై ఉన్న బటన్ ఉపయోగించండి.", "సరిపోలే వంటకాలు దొరకలేదు. మరోసారి ప్రయత్నించండి."),
"hi-IN":("आपके लिए विकल्प स्क्रीन पर हैं। पहला विकल्प", "रुपये", "मिनट", "मैं पूरी बात नहीं समझ पाया। दोबारा बोलें या अंग्रेज़ी में कोशिश करें।", "ऑर्डर करने के लिए स्क्रीन पर बटन का उपयोग करें।", "कोई मेल खाता खाना नहीं मिला। फिर कोशिश करें।"),
"kn-IN":("ನಿಮಗೆ ಹೊಂದುವ ಆಯ್ಕೆಗಳು ಪರದೆಯಲ್ಲಿವೆ. ಮೊದಲ ಆಯ್ಕೆ", "ರೂಪಾಯಿ", "ನಿಮಿಷ", "ನಿಮ್ಮ ವಿನಂತಿ ಸಂಪೂರ್ಣವಾಗಿ ಅರ್ಥವಾಗಲಿಲ್ಲ. ಮತ್ತೆ ಹೇಳಿ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಪ್ರಯತ್ನಿಸಿ.", "ಆರ್ಡರ್ ಮಾಡಲು ಪರದೆಯ ಬಟನ್ ಬಳಸಿ.", "ಹೊಂದುವ ಆಹಾರ ಸಿಗಲಿಲ್ಲ. ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.")
}
def normalize(text,locale):
    for lang,pattern in RANGES.items():
        if re.search(pattern,text):locale=lang;break
    if locale not in PHRASES:return text,locale,True
    s="".join(str(unicodedata.decimal(x)) if x.isdecimal() else x for x in unicodedata.normalize("NFC",text))
    for phrase,replacement in sorted(PHRASES[locale].items(),key=lambda x:-len(x[0])):
        s=s.replace(phrase," "+replacement+" ")
    if any(re.search(p,s) for p in RANGES.values()):return s,locale,False
    s=re.sub(r"\b(\d+)\s*(?:rupees\s*)?(under|up to)\b",r"\2 \1",s,flags=re.I)
    return " ".join(s.split()),locale,True
def spoken_reply(locale,action,matches,blocked=False):
    if locale not in REPLIES:return None
    a,currency,mins,clarify,order,empty=REPLIES[locale]
    if blocked:return order
    if action=="search":
        if not matches:return empty
        first=matches[0]
        return f"{a}: {first['items'][0]['name']}, {first['total']} {currency}, {first['eta']} {mins}."
    return clarify
