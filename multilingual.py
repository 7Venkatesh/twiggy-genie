"""Conservative offline language bridge for common spoken menu requests."""
import re, unicodedata
LOCALES=("en-IN","te-IN","hi-IN","kn-IN","ml-IN","ta-IN","mr-IN")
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
PHRASES.update({
"ml-IN":{
"നിലക്കടല വേണ്ട":"no peanuts","കപ്പലണ്ടി വേണ്ട":"no peanuts","നിലക്കടല ഇല്ലാതെ":"no peanuts","പാൽ വേണ്ട":"no dairy","മുട്ട വേണ്ട":"no eggs","സസ്യാഹാര ഭക്ഷണം":"vegetarian food","സസ്യാഹാരം":"vegetarian food","വെജിറ്റേറിയൻ":"vegetarian","വെജ്":"veg","ചിക്കൻ ബിരിയാണി":"chicken biryani","ബിരിയാണി":"biryani","ദോശ":"dosa","പനീർ":"paneer","ഇഡ്ലി":"idli","ചിക്കൻ":"chicken","ഭക്ഷണം":"food","ഊണ്":"food","എനിക്ക്":"","വേണം":"","കാണിക്കൂ":"","ദയവായി":"","രൂപയ്ക്ക് താഴെ":"under","രൂപയിൽ താഴെ":"under","രൂപയ്ക്ക് ഉള്ളിൽ":"under","രൂപ വരെ":"up to","രൂപ":"rupees","മിനിറ്റിനുള്ളിൽ":"minutes","മുന്നൂറ്":"300","ഇരുനൂറ്":"200","അഞ്ഞൂറ്":"500","നൂറ്":"100","കുറഞ്ഞ വില":"cheapest first","വേഗത്തിലുള്ള ഡെലിവറി":"fastest delivery","ഓർഡർ ചെയ്യൂ":"place order","ഓർഡർ":"place order","കാർട്ട്":"cart"},
"ta-IN":{
"வேர்க்கடலை வேண்டாம்":"no peanuts","வேர்க்கடலை இல்லாமல்":"no peanuts","நிலக்கடலை வேண்டாம்":"no peanuts","பால் வேண்டாம்":"no dairy","முட்டை வேண்டாம்":"no eggs","சைவ உணவு":"vegetarian food","சைவம்":"vegetarian food","சைவ":"vegetarian","வெஜ்":"veg","சிக்கன் பிரியாணி":"chicken biryani","பிரியாணி":"biryani","தோசை":"dosa","பனீர்":"paneer","இட்லி":"idli","சிக்கன்":"chicken","உணவு":"food","சாப்பாடு":"food","எனக்கு":"","வேண்டும்":"","காட்டுங்கள்":"","தயவுசெய்து":"","ரூபாய்க்கு கீழ்":"under","ரூபாய்க்குள்":"under","ரூபாய்க்கும் குறைவாக":"under","ரூபாய் வரை":"up to","ரூபாய்":"rupees","நிமிடத்தில்":"minutes","முன்னூறு":"300","இருநூறு":"200","ஐநூறு":"500","நூறு":"100","குறைந்த விலை":"cheapest first","விரைவான டெலிவரி":"fastest delivery","ஆர்டர் செய்":"place order","ஆர்டர்":"place order","கார்ட்":"cart"},
"mr-IN":{
"शेंगदाणे नको":"no peanuts","शेंगदाण्याशिवाय":"no peanuts","शेंगदाणे नकोत":"no peanuts","दूध नको":"no dairy","अंडी नको":"no eggs","शाकाहारी जेवण":"vegetarian food","शाकाहारी":"vegetarian","व्हेज":"veg","चिकन बिर्याणी":"chicken biryani","बिर्याणी":"biryani","डोसा":"dosa","पनीर":"paneer","इडली":"idli","चिकन":"chicken","जेवण":"food","खाणे":"food","मला":"","पाहिजे":"","हवे":"","दाखवा":"","कृपया":"","रुपयांपेक्षा कमी":"under","रुपयांच्या आत":"under","रुपयांपर्यंत":"up to","रुपये":"rupees","रुपयांत":"up to","मिनिटांत":"minutes","तीनशे":"300","दोनशे":"200","पाचशे":"500","शंभर":"100","सर्वात स्वस्त":"cheapest first","लवकर डिलिव्हरी":"fastest delivery","ऑर्डर करा":"place order","ऑर्डर":"place order","कार्ट":"cart"}
})
RANGES.update({"ml-IN":r"[\u0d00-\u0d7f]","ta-IN":r"[\u0b80-\u0bff]","mr-IN":r"[\u0900-\u097f]"})
REPLIES.update({
"ml-IN":("നിങ്ങൾക്ക് അനുയോജ്യമായ ഭക്ഷണം സ്ക്രീനിലുണ്ട്. ആദ്യത്തെ തിരഞ്ഞെടുപ്പ്","രൂപ","മിനിറ്റ്","മുഴുവൻ അഭ്യർത്ഥനയും മനസ്സിലായില്ല. വീണ്ടും പറയുക അല്ലെങ്കിൽ ഇംഗ്ലീഷിൽ ശ്രമിക്കുക.","ഓർഡർ ചെയ്യാൻ സ്ക്രീനിലെ ബട്ടൺ ഉപയോഗിക്കുക.","യോജിക്കുന്ന ഭക്ഷണം കണ്ടെത്തിയില്ല. വീണ്ടും ശ്രമിക്കുക."),
"ta-IN":("உங்களுக்கான உணவு விருப்பங்கள் திரையில் உள்ளன. முதல் விருப்பம்","ரூபாய்","நிமிடங்கள்","முழு கோரிக்கையும் புரியவில்லை. மீண்டும் சொல்லுங்கள் அல்லது ஆங்கிலத்தில் முயற்சி செய்யுங்கள்.","ஆர்டர் செய்ய திரையில் உள்ள பொத்தானைப் பயன்படுத்துங்கள்.","பொருத்தமான உணவு கிடைக்கவில்லை. மீண்டும் முயற்சி செய்யுங்கள்."),
"mr-IN":("तुमच्यासाठी पर्याय स्क्रीनवर आहेत. पहिला पर्याय","रुपये","मिनिटे","पूर्ण विनंती समजली नाही. पुन्हा सांगा किंवा इंग्रजीत प्रयत्न करा.","ऑर्डर करण्यासाठी स्क्रीनवरील बटण वापरा.","जुळणारे जेवण मिळाले नाही. पुन्हा प्रयत्न करा.")
})

PHRASES["te-IN"].update({"కారంగా":"spicy","మసాలా":"spicy","కారం":"spicy","మంచి":"","చాలా":"", "తక్కువ":"under"})
PHRASES["hi-IN"].update({"मसालेदार":"spicy","तीखा":"spicy","तीखी":"spicy","गरम":"hot","अच्छा":"","अच्छी":""})
PHRASES["kn-IN"].update({"ಖಾರವಾದ":"spicy","ಖಾರ":"spicy","ಬಿಸಿ":"hot","ಒಳ್ಳೆಯ":""})
PHRASES["ml-IN"].update({"എരിവുള്ള":"spicy","എരിവ്":"spicy","ചൂടുള്ള":"hot","നല്ല":""})
PHRASES["ta-IN"].update({"காரமான":"spicy","காரம்":"spicy","சூடான":"hot","நல்ல":""})
PHRASES["mr-IN"].update({"तिखट":"spicy","मसालेदार":"spicy","गरम":"hot","चांगले":""})

def normalize(text,locale):
    if locale not in RANGES or not re.search(RANGES[locale],text):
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
