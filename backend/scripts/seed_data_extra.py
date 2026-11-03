"""One-off generator (kept for reference): appends the workstream-F skills and roles to db/seeds/skills.json and
roles.json in their existing one-entry-per-line format. Idempotent: entries already present are skipped.

    python -m scripts.seed_data_extra        (from backend/), then python -m scripts.seed

Assamese names marked R are translations (not transliterations) and are flagged REVIEW_AS for a native reviewer.
No salary figures or vacancy counts are added anywhere.
"""
from __future__ import annotations

import json
from pathlib import Path

SEEDS = Path(__file__).resolve().parents[2] / "db" / "seeds"
NPTEL = ("NPTEL courses", "https://nptel.ac.in/courses")
SWAYAM = ("SWAYAM free courses", "https://swayam.gov.in/")
KHAN = ("Khan Academy", "https://www.khanacademy.org/")
MSL = ("Microsoft Learn", "https://learn.microsoft.com/en-us/training/")
SKILLSHOP = ("Google Skillshop", "https://skillshop.withgoogle.com/")
HUBSPOT = ("HubSpot Academy (free)", "https://academy.hubspot.com/")
NCERT = ("NCERT textbooks", "https://ncert.nic.in/textbook.php")
DIKSHA = ("DIKSHA for teachers", "https://diksha.gov.in/")
KAGGLE = ("Kaggle Learn", "https://www.kaggle.com/learn")

# (en, as, cat, romanized aliases, other aliases, resources, review_flag)
S = [
    # tech: ML / AI
    ("PyTorch", "পাইটৰ্চ", "tool", ["paitorch"], ["torch"], [("PyTorch tutorials", "https://pytorch.org/tutorials/")], False),
    ("TensorFlow", "টেন্সৰফ্ল'", "tool", ["tensorflow"], ["tf", "keras"], [("TensorFlow tutorials", "https://www.tensorflow.org/tutorials")], False),
    ("MLOps", "এমএল অপছ", "domain", ["mlops"], ["ml ops", "model deployment"], [("Made With ML", "https://madewithml.com/")], False),
    ("Computer Vision", "কম্পিউটাৰ ভিজন", "domain", ["computer vision"], ["image processing", "cv"], [KAGGLE], False),
    ("OpenCV", "অ'পেনচিভি", "tool", ["opencv"], ["open cv"], [("OpenCV tutorials", "https://docs.opencv.org/4.x/d9/df8/tutorial_root.html")], False),
    ("Generative AI", "জেনেৰেটিভ এআই", "domain", ["generative ai", "gen ai"], ["genai", "llm", "large language models"], [("Hugging Face Learn", "https://huggingface.co/learn")], False),
    ("Prompt Engineering", "প্ৰম্প্ট ইঞ্জিনিয়াৰিং", "domain", ["prompt engineering"], ["prompting"], [("Hugging Face Learn", "https://huggingface.co/learn")], False),
    ("Hugging Face Transformers", "হাগিং ফেচ ট্ৰান্সফৰ্মাৰ্ছ", "tool", ["hugging face"], ["huggingface", "transformers"], [("Hugging Face course", "https://huggingface.co/learn")], False),
    ("Feature Engineering", "ফিচাৰ ইঞ্জিনিয়াৰিং", "domain", ["feature engineering"], [], [KAGGLE], False),
    ("Time Series Analysis", "টাইম ছিৰিজ বিশ্লেষণ", "domain", ["time series"], ["forecasting"], [KAGGLE], False),
    ("Probability", "সম্ভাৱিতা", "domain", ["probability", "sombhabita"], [], [KHAN], False),
    ("Linear Algebra", "ৰৈখিক বীজগণিত", "domain", ["linear algebra"], ["matrices"], [KHAN], True),
    ("Hypothesis Testing", "হাইপ'থেছিছ টেষ্টিং", "domain", ["hypothesis testing"], ["t-test", "chi-square"], [KHAN], False),
    ("SPSS", "এছপিএছএছ", "tool", ["spss"], [], [], False),
    ("Looker Studio", "লুকাৰ ষ্টুডিঅ'", "tool", ["looker studio"], ["google data studio", "data studio"], [SKILLSHOP], False),
    ("Data Modeling", "ডাটা মডেলিং", "domain", ["data modelling"], ["data modelling", "er diagram"], [NPTEL], False),
    ("Data Warehousing", "ডাটা ৱেৰহাউছিং", "domain", ["data warehouse"], ["data warehouse", "olap"], [NPTEL], False),
    ("Apache Spark", "এপাচি স্পাৰ্ক", "tool", ["spark"], ["pyspark", "spark"], [("Spark quick start", "https://spark.apache.org/docs/latest/quick-start.html")], False),
    ("Hadoop", "হাড়ুপ", "tool", ["hadoop"], ["hdfs", "mapreduce"], [NPTEL], False),
    ("Apache Airflow", "এপাচি এয়াৰফ্ল'", "tool", ["airflow"], ["airflow"], [("Airflow docs", "https://airflow.apache.org/docs/")], False),
    ("BigQuery", "বিগকুৱেৰী", "tool", ["bigquery"], ["big query"], [("Google Cloud Skills Boost", "https://www.cloudskillsboost.google/")], False),
    # tech: languages, web, backend
    ("Go", "গ' প্ৰগ্ৰেমিং", "language", ["golang"], ["golang"], [("A Tour of Go", "https://go.dev/tour/")], False),
    ("Rust", "ৰাষ্ট", "language", ["rust"], [], [("The Rust Book", "https://doc.rust-lang.org/book/")], False),
    ("Swift", "চুইফ্ট", "language", ["swift"], ["ios development"], [("Swift: getting started", "https://www.swift.org/getting-started/")], False),
    ("Angular", "এংগুলাৰ", "tool", ["angular"], ["angularjs"], [("Angular tutorials", "https://angular.dev/tutorials")], False),
    ("Redux", "ৰিডাক্স", "tool", ["redux"], ["redux toolkit"], [("Redux essentials", "https://redux.js.org/tutorials/essentials/part-1-overview-concepts")], False),
    ("Sass", "ছাছ", "tool", ["sass", "scss"], ["scss"], [("Sass guide", "https://sass-lang.com/guide/")], False),
    ("jQuery", "জে কুৱেৰী", "tool", ["jquery"], [], [("jQuery learning center", "https://learn.jquery.com/")], False),
    ("Laravel", "লাৰাভেল", "tool", ["laravel"], [], [("Laravel docs", "https://laravel.com/docs")], False),
    ("Microservices", "মাইক্ৰ'ছাৰ্ভিচ", "domain", ["microservices"], ["microservice architecture"], [NPTEL], False),
    ("Redis", "ৰেডিছ", "tool", ["redis"], [], [("Redis learn", "https://redis.io/learn")], False),
    ("Elasticsearch", "ইলাষ্টিকছাৰ্চ", "tool", ["elasticsearch"], ["elastic search", "elk"], [], False),
    ("Postman", "পোষ্টমেন", "tool", ["postman"], [], [("Postman learning center", "https://learning.postman.com/")], False),
    # tech: cloud / devops
    ("Microsoft Azure", "মাইক্ৰ'ছফ্ট এজুৰ", "tool", ["azure"], ["azure"], [MSL], False),
    ("Google Cloud", "গুগল ক্লাউড", "tool", ["google cloud", "gcp"], ["gcp", "google cloud platform"], [("Google Cloud Skills Boost", "https://www.cloudskillsboost.google/")], False),
    ("Shell Scripting", "শ্বেল স্ক্ৰিপ্টিং", "tool", ["shell script", "bash"], ["bash", "bash scripting", "shell"], [("Linux Journey", "https://linuxjourney.com/")], False),
    ("Terraform", "টেৰাফৰ্ম", "tool", ["terraform"], ["infrastructure as code", "iac"], [("Terraform tutorials", "https://developer.hashicorp.com/terraform/tutorials")], False),
    ("Ansible", "এন্সিবল", "tool", ["ansible"], [], [("Ansible docs", "https://docs.ansible.com/")], False),
    ("Jenkins", "জেনকিন্স", "tool", ["jenkins"], [], [("Jenkins tutorials", "https://www.jenkins.io/doc/tutorials/")], False),
    ("Nginx", "এনজিনএক্স", "tool", ["nginx"], [], [("Nginx beginner's guide", "https://nginx.org/en/docs/beginners_guide.html")], False),
    ("Monitoring and Logging", "মনিটৰিং আৰু লগিং", "domain", ["monitoring"], ["prometheus", "grafana", "observability"], [("Prometheus docs", "https://prometheus.io/docs/introduction/overview/")], False),
    # tech: testing
    ("Manual Testing", "মেনুৱেল টেষ্টিং", "domain", ["manual testing"], ["functional testing"], [NPTEL], False),
    ("Test Case Design", "টেষ্ট কেছ ডিজাইন", "domain", ["test case"], ["test cases", "test plan"], [NPTEL], False),
    ("Selenium", "চেলেনিয়াম", "tool", ["selenium"], ["selenium webdriver"], [("Selenium documentation", "https://www.selenium.dev/documentation/")], False),
    ("API Testing", "এপিআই টেষ্টিং", "domain", ["api testing"], [], [("Postman learning center", "https://learning.postman.com/")], False),
    ("Cypress", "চাইপ্ৰেছ", "tool", ["cypress"], [], [("Cypress docs", "https://docs.cypress.io/")], False),
    ("JUnit", "জেইউনিট", "tool", ["junit"], [], [("JUnit 5 user guide", "https://junit.org/junit5/docs/current/user-guide/")], False),
    ("pytest", "পাইটেষ্ট", "tool", ["pytest"], [], [("pytest docs", "https://docs.pytest.org/")], False),
    # tech: security
    ("Network Security", "নেটৱৰ্ক সুৰক্ষা", "domain", ["network security"], [], [NPTEL], True),
    ("Ethical Hacking", "এথিকেল হেকিং", "domain", ["ethical hacking"], ["penetration testing", "pentesting"], [NPTEL], False),
    ("SIEM", "এছআইইএম", "tool", ["siem"], ["splunk", "security monitoring"], [], False),
    ("Wireshark", "ৱাইয়াৰশ্বাৰ্ক", "tool", ["wireshark"], [], [("Wireshark docs", "https://www.wireshark.org/docs/")], False),
    ("Incident Response", "ইন্সিডেণ্ট ৰেস্পন্স", "domain", ["incident response"], [], [], False),
    ("Cryptography", "ক্ৰিপ্টোগ্ৰাফী", "domain", ["cryptography"], ["encryption"], [NPTEL], False),
    ("OWASP Top 10", "অ'ৱাস্প টপ টেন", "domain", ["owasp"], ["web security"], [("OWASP Top 10", "https://owasp.org/www-project-top-ten/")], False),
    ("Firewalls", "ফায়াৰৱাল", "domain", ["firewall"], ["firewall"], [], False),
    # electronics / embedded
    ("Embedded Systems", "এম্বেডেড ছিষ্টেম", "domain", ["embedded"], ["embedded c"], [NPTEL], False),
    ("Microcontrollers", "মাইক্ৰ'কণ্ট্ৰ'লাৰ", "domain", ["microcontroller"], ["8051", "avr"], [NPTEL], False),
    ("Arduino", "আৰ্ডুইন'", "tool", ["arduino"], [], [("Arduino docs: learn", "https://docs.arduino.cc/learn/")], False),
    ("Raspberry Pi", "ৰাস্পবেৰী পাই", "tool", ["raspberry pi"], [], [("Raspberry Pi documentation", "https://www.raspberrypi.com/documentation/")], False),
    ("IoT", "ইণ্টাৰনেট অৱ থিংছ", "domain", ["iot"], ["internet of things"], [NPTEL], False),
    ("Digital Electronics", "ডিজিটেল ইলেক্ট্ৰনিক্স", "domain", ["digital electronics"], ["logic design"], [NPTEL], False),
    ("Analog Electronics", "এনালগ ইলেক্ট্ৰনিক্স", "domain", ["analog electronics"], ["analog circuits"], [NPTEL], False),
    ("VLSI Design", "ভিএলএছআই ডিজাইন", "domain", ["vlsi"], ["verilog", "vhdl"], [NPTEL], False),
    ("Signal Processing", "চিগনেল প্ৰচেছিং", "domain", ["signal processing"], ["dsp"], [NPTEL], False),
    ("Control Systems", "কণ্ট্ৰ'ল ছিষ্টেম", "domain", ["control systems"], [], [NPTEL], False),
    # core engineering
    ("Power Systems", "পাৱাৰ ছিষ্টেম", "domain", ["power systems"], ["power system"], [NPTEL], False),
    ("Electrical Machines", "বৈদ্যুতিক যন্ত্ৰ", "domain", ["electrical machines"], ["transformers and motors"], [NPTEL], True),
    ("PLC and SCADA", "পিএলচি আৰু স্কাডা", "tool", ["plc", "scada"], ["plc", "scada"], [NPTEL], False),
    ("Electrical Safety", "বৈদ্যুতিক সুৰক্ষা", "domain", ["electrical safety"], [], [NPTEL], True),
    ("Renewable Energy", "নবীকৰণযোগ্য শক্তি", "domain", ["renewable energy"], ["solar energy", "solar pv"], [NPTEL], True),
    ("SolidWorks", "ছলিডৱৰ্কছ", "tool", ["solidworks"], ["solid works"], [], False),
    ("CATIA", "কেটিয়া", "tool", ["catia"], [], [], False),
    ("ANSYS", "এনছিছ", "tool", ["ansys"], ["fea", "finite element analysis"], [NPTEL], False),
    ("Manufacturing Processes", "উৎপাদন প্ৰক্ৰিয়া", "domain", ["manufacturing"], ["machining", "casting", "welding"], [NPTEL], True),
    ("CNC Machining", "চিএনচি মেচিনিং", "domain", ["cnc"], ["cnc programming"], [NPTEL], False),
    ("HVAC", "এইচভিএচি", "domain", ["hvac"], ["refrigeration and air conditioning"], [NPTEL], False),
    ("Structural Analysis", "গাঁথনি বিশ্লেষণ", "domain", ["structural analysis"], ["structural engineering"], [NPTEL], True),
    ("Surveying", "জৰীপ", "domain", ["surveying", "survey"], ["total station", "levelling"], [NPTEL], True),
    ("Building Materials and Construction", "নিৰ্মাণ সামগ্ৰী আৰু নিৰ্মাণ", "domain", ["building construction"], ["construction technology"], [NPTEL], True),
    ("Estimation and Costing", "আনুমানিক ব্যয় নিৰ্ধাৰণ", "domain", ["estimation", "costing"], ["quantity surveying", "boq"], [NPTEL], True),
    ("Concrete Technology", "কংক্ৰিট প্ৰযুক্তি", "domain", ["concrete"], ["rcc design"], [NPTEL], True),
    ("STAAD.Pro", "ষ্টাড প্ৰ'", "tool", ["staad"], ["staad pro"], [], False),
    ("Revit", "ৰেভিট", "tool", ["revit"], ["bim"], [], False),
    ("Geotechnical Engineering", "ভূ-কাৰিকৰী অভিযান্ত্ৰিকতা", "domain", ["geotechnical"], ["soil mechanics"], [NPTEL], True),
    ("Transportation Engineering", "পৰিবহণ অভিযান্ত্ৰিকতা", "domain", ["transportation engineering"], ["highway engineering"], [NPTEL], True),
    ("Environmental Engineering", "পৰিৱেশ অভিযান্ত্ৰিকতা", "domain", ["environmental engineering"], ["water treatment"], [NPTEL], True),
    ("GIS", "জিআইএছ", "tool", ["gis", "qgis"], ["qgis", "arcgis", "remote sensing"], [("QGIS training manual", "https://docs.qgis.org/latest/en/docs/training_manual/")], False),
    ("Hydrology", "জলবিজ্ঞান", "domain", ["hydrology"], ["flood management"], [NPTEL], True),
    # business, finance, office
    ("Financial Accounting", "বিত্তীয় হিচাপ", "domain", ["financial accounting"], ["bookkeeping"], [SWAYAM], True),
    ("GST", "জিএছটি", "domain", ["gst"], ["goods and services tax"], [("GST tutorials (official)", "https://tutorial.gst.gov.in/")], False),
    ("Taxation", "কৰ ব্যৱস্থা", "domain", ["taxation", "income tax"], ["income tax"], [SWAYAM], True),
    ("Auditing", "নিৰীক্ষণ", "domain", ["auditing", "audit"], ["audit"], [SWAYAM], True),
    ("Financial Analysis", "বিত্তীয় বিশ্লেষণ", "domain", ["financial analysis"], ["financial modelling"], [SWAYAM], True),
    ("Market Research", "বজাৰ গৱেষণা", "domain", ["market research"], ["survey design"], [SWAYAM], True),
    ("HR Management", "মানৱ সম্পদ ব্যৱস্থাপনা", "domain", ["hr", "human resource"], ["human resources", "hrm"], [SWAYAM], True),
    ("Recruitment", "নিযুক্তি প্ৰক্ৰিয়া", "domain", ["recruitment", "hiring"], ["talent acquisition"], [], True),
    ("Office Administration", "কাৰ্যালয় প্ৰশাসন", "domain", ["office administration"], ["office management"], [], True),
    ("Microsoft Word", "মাইক্ৰ'ছফ্ট ৱৰ্ড", "tool", ["ms word"], ["word"], [MSL], False),
    ("Microsoft PowerPoint", "মাইক্ৰ'ছফ্ট পাৱাৰপইণ্ট", "tool", ["powerpoint", "ppt"], ["ppt"], [MSL], False),
    ("Data Entry", "ডাটা এণ্ট্ৰি", "domain", ["data entry"], [], [], False),
    ("Typing Speed", "টাইপিং দক্ষতা", "domain", ["typing"], ["typing speed", "touch typing"], [], True),
    ("CRM Software", "চিআৰএম ছফ্টৱেৰ", "tool", ["crm"], ["salesforce", "zoho crm", "freshdesk"], [HUBSPOT], False),
    ("E-commerce Operations", "ই-কমাৰ্চ পৰিচালনা", "domain", ["ecommerce"], ["e commerce"], [], True),
    ("Logistics", "লজিষ্টিক্স", "domain", ["logistics"], ["warehousing"], [SWAYAM], False),
    ("Retail Management", "খুচুৰা ব্যৱসায় ব্যৱস্থাপনা", "domain", ["retail"], ["store operations"], [], True),
    ("Tourism Management", "পৰ্যটন ব্যৱস্থাপনা", "domain", ["tourism"], ["travel and tourism"], [SWAYAM], True),
    ("Hospitality", "আতিথ্য সেৱা", "domain", ["hospitality"], ["hotel management"], [], True),
    # marketing, media, writing
    ("Social Media Marketing", "ছ'চিয়েল মিডিয়া মাৰ্কেটিং", "domain", ["social media"], ["smm", "instagram marketing"], [HUBSPOT], False),
    ("Google Ads", "গুগল এডছ", "tool", ["google ads"], ["adwords", "ppc", "sem"], [SKILLSHOP], False),
    ("Email Marketing", "ইমেইল মাৰ্কেটিং", "domain", ["email marketing"], ["mailchimp"], [HUBSPOT], False),
    ("Copywriting", "কপিৰাইটিং", "domain", ["copywriting"], ["ad copy"], [HUBSPOT], False),
    ("Editing and Proofreading", "সম্পাদনা আৰু প্ৰুফ পঢ়া", "domain", ["proofreading", "editing"], ["copy editing"], [], True),
    ("Translation (Assamese-English)", "অনুবাদ (অসমীয়া-ইংৰাজী)", "domain", ["translation", "onubad"], ["translator", "অনুবাদ"], [], True),
    ("Journalism", "সাংবাদিকতা", "domain", ["journalism"], ["reporting", "news writing"], [SWAYAM], True),
    ("Video Editing", "ভিডিঅ' সম্পাদনা", "domain", ["video editing"], ["premiere pro", "davinci resolve"], [], True),
    ("Photography", "ফট'গ্ৰাফী", "domain", ["photography"], [], [], False),
    ("Graphic Design", "গ্ৰাফিক ডিজাইন", "domain", ["graphic design"], ["graphics"], [("Canva Design School", "https://www.canva.com/designschool/")], False),
    ("UX Writing", "ইউএক্স ৰাইটিং", "domain", ["ux writing"], ["microcopy"], [], False),
    # government exams, general
    ("Reading Comprehension", "পাঠ বুজি পোৱা দক্ষতা", "exam", ["comprehension"], [], [NCERT], True),
    ("General Science", "সাধাৰণ বিজ্ঞান", "exam", ["general science"], ["science"], [NCERT], True),
    ("Elementary Mathematics", "প্ৰাথমিক গণিত", "exam", ["mathematics", "ganit"], ["arithmetic", "maths"], [NCERT, KHAN], True),
    ("Indian History", "ভাৰতৰ ইতিহাস", "exam", ["indian history", "itihash"], ["history of india"], [NCERT], True),
    ("Indian Geography", "ভাৰতৰ ভূগোল", "exam", ["indian geography", "bhugol"], ["geography of india"], [NCERT], True),
    ("North East India Studies", "উত্তৰ-পূব ভাৰত অধ্যয়ন", "exam", ["north east"], ["northeast india", "ne india"], [], True),
    ("Mental Ability", "মানসিক দক্ষতা", "exam", ["mental ability"], ["logical reasoning"], [], True),
    # agriculture, rural, Assam livelihoods
    ("Horticulture", "উদ্যান শস্য", "domain", ["horticulture"], [], [SWAYAM], True),
    ("Agricultural Extension", "কৃষি সম্প্ৰসাৰণ", "domain", ["agricultural extension"], ["agri extension"], [SWAYAM], True),
    ("Sericulture", "ৰেচম খেতি", "domain", ["sericulture", "muga", "eri"], ["muga silk", "silk farming"], [SWAYAM], True),
    ("Fisheries", "মৎস্য পালন", "domain", ["fisheries", "fish farming"], ["aquaculture"], [SWAYAM], True),
    ("Organic Farming", "জৈৱিক খেতি", "domain", ["organic farming"], [], [SWAYAM], True),
    ("Food Processing", "খাদ্য প্ৰক্ৰিয়াকৰণ", "domain", ["food processing"], ["food technology"], [SWAYAM], True),
    ("Rural Development", "গ্ৰাম্য উন্নয়ন", "domain", ["rural development"], [], [SWAYAM], True),
    ("Handloom and Textiles", "তাঁতশাল আৰু বস্ত্ৰ", "domain", ["handloom", "taat"], ["weaving", "textiles"], [], True),
    # education
    ("Child Development and Pedagogy", "শিশু বিকাশ আৰু শিক্ষণ পদ্ধতি", "exam", ["child development", "pedagogy", "cdp"], ["cdp", "tet pedagogy"], [DIKSHA, NCERT], True),
    ("Lesson Planning", "পাঠ পৰিকল্পনা", "domain", ["lesson plan"], ["lesson plans"], [DIKSHA], True),
    ("Classroom Management", "শ্ৰেণীকোঠা পৰিচালনা", "domain", ["classroom management"], [], [DIKSHA], True),
    ("Educational Technology", "শিক্ষা প্ৰযুক্তি", "domain", ["edtech"], ["ict in education"], [DIKSHA, SWAYAM], True),
    ("Assessment and Evaluation", "মূল্যায়ন", "domain", ["assessment", "evaluation"], ["continuous assessment"], [DIKSHA], True),
    ("Inclusive Education", "অন্তৰ্ভুক্তিমূলক শিক্ষা", "domain", ["inclusive education"], ["special education"], [DIKSHA], True),
    # soft skills
    ("Emotional Intelligence", "আৱেগিক বুদ্ধিমত্তা", "soft", ["emotional intelligence"], ["eq"], [], True),
    ("Conflict Resolution", "বিবাদ সমাধান", "soft", ["conflict resolution"], [], [], True),
    ("Creativity", "সৃজনশীলতা", "soft", ["creativity"], ["creative thinking"], [], True),
    ("Active Listening", "মনোযোগেৰে শুনা", "soft", ["active listening"], ["listening"], [], True),
    ("Stakeholder Management", "অংশীদাৰ ব্যৱস্থাপনা", "soft", ["stakeholder management"], [], [], True),
    ("Mentoring", "পথ প্ৰদৰ্শন", "soft", ["mentoring"], ["coaching"], [], True),
    ("Multitasking", "একেলগে বহু কাম", "soft", ["multitasking"], [], [], True),
    ("First Aid", "প্ৰাথমিক চিকিৎসা", "domain", ["first aid"], [], [], True),
]

# Role families added by these roles (scoring configs mirror the closest existing family).
CONFIGS = [
    {"role_family": "core", "version": 1, "weights": {"skill_coverage": 0.35, "evidence_strength": 0.20, "recency_depth": 0.10, "role_signals": 0.15, "parseability": 0.10, "language_clarity": 0.05, "completeness": 0.05}},
    {"role_family": "marketing", "version": 1, "weights": {"skill_coverage": 0.30, "evidence_strength": 0.20, "recency_depth": 0.10, "role_signals": 0.15, "parseability": 0.10, "language_clarity": 0.05, "completeness": 0.10}},
    {"role_family": "education", "version": 1, "weights": {"skill_coverage": 0.35, "evidence_strength": 0.10, "recency_depth": 0.05, "role_signals": 0.25, "parseability": 0.10, "language_clarity": 0.05, "completeness": 0.10}},
    {"role_family": "services", "version": 1, "weights": {"skill_coverage": 0.35, "evidence_strength": 0.15, "recency_depth": 0.05, "role_signals": 0.15, "parseability": 0.10, "language_clarity": 0.10, "completeness": 0.10}},
]


def sig(key, en, as_, any_=None, section=None, points=1):
    d = {"key": key, "label_en": en, "label_as": as_, "points": points}
    if any_:
        d["any"] = any_
    if section:
        d["section"] = section
    return d


PROJECTS = sig("projects", "a Projects section", "এটা Projects শিতান", section="projects")
CERT = sig("certification", "a certificate (NPTEL, Coursera, SWAYAM)", "এখন প্ৰমাণপত্ৰ (NPTEL, Coursera, SWAYAM)",
           ["certif", "nptel", "coursera", "swayam", "প্ৰমাণপত্ৰ"])
INTERN = sig("internship", "an internship or real work experience", "এটা ইণ্টাৰ্নশ্বিপ বা বাস্তৱ কামৰ অভিজ্ঞতা",
             ["intern", "internship", "ইণ্টাৰ্নশ্বিপ", "apprentice"])
GITHUB = sig("portfolio", "a GitHub link with your code", "আপোনাৰ ক'ডৰ GitHub লিংক", ["github.com"])
MOCKS = sig("mock_tests", "mock tests or previous papers practised", "মক টেষ্ট বা আগৰ প্ৰশ্নকাকতৰ অনুশীলন",
            ["mock test", "previous year", "test series", "মক টেষ্ট"])

R = [
    {"title_en": "ML Engineer", "title_as": "এমএল ইঞ্জিনিয়াৰ", "role_family": "tech", "region": "IN",
     "config": {"weeks": 10, "signals": [GITHUB, PROJECTS, CERT, sig("kaggle", "a Kaggle profile or competition", "এটা Kaggle প্ৰ'ফাইল বা প্ৰতিযোগিতা", ["kaggle.com", "kaggle"])],
                "notes_en": "Entry-level ML roles look for strong Python, statistics and one end-to-end project you can explain.",
                "notes_as": "আৰম্ভণি স্তৰৰ ML পদত ভাল Python, statistics আৰু আপুনি বুজাব পৰা এটা সম্পূৰ্ণ প্ৰজেক্ট বিচৰা হয়।"},
     "skills": [["Python", 0.9, True], ["Machine Learning", 0.9, True], ["Statistics", 0.7, True], ["Scikit-learn", 0.7, True],
                ["Pandas", 0.6, False], ["NumPy", 0.5, False], ["Deep Learning", 0.6, False], ["PyTorch", 0.55, False],
                ["TensorFlow", 0.5, False], ["SQL", 0.5, False], ["Feature Engineering", 0.5, False], ["Git", 0.4, False],
                ["MLOps", 0.4, False], ["Docker", 0.3, False], ["Linear Algebra", 0.4, False]]},
    {"title_en": "DevOps / Cloud Engineer", "title_as": "ডেভঅপছ / ক্লাউড ইঞ্জিনিয়াৰ", "role_family": "tech", "region": "IN",
     "config": {"weeks": 10, "signals": [GITHUB, PROJECTS, sig("cloud_cert", "a cloud certificate (AWS, Azure, Google Cloud)", "এখন ক্লাউড প্ৰমাণপত্ৰ (AWS, Azure, Google Cloud)", ["aws certified", "az-900", "cloud practitioner", "associate cloud engineer", "certif"]), INTERN],
                "notes_en": "Start with Linux, networking basics and one cloud; show a deployed project with a CI/CD pipeline.",
                "notes_as": "Linux, নেটৱৰ্কৰ মূল কথা আৰু এটা cloud ৰে আৰম্ভ কৰক; CI/CD pipeline থকা এটা deploy কৰা প্ৰজেক্ট দেখুৱাওক।"},
     "skills": [["Linux", 0.9, True], ["Cloud Computing", 0.8, True], ["Docker", 0.8, True], ["CI/CD", 0.7, True],
                ["Shell Scripting", 0.7, False], ["AWS", 0.7, False], ["Git", 0.6, False], ["Kubernetes", 0.6, False],
                ["Computer Networks", 0.5, False], ["Terraform", 0.5, False], ["Monitoring and Logging", 0.4, False],
                ["Python", 0.4, False], ["Jenkins", 0.4, False], ["Nginx", 0.3, False]]},
    {"title_en": "QA / Test Engineer", "title_as": "কিউএ / টেষ্ট ইঞ্জিনিয়াৰ", "role_family": "tech", "region": "IN",
     "config": {"weeks": 8, "signals": [PROJECTS, CERT, GITHUB, INTERN],
                "notes_en": "Testing roles check manual test design first, then one automation tool and basic SQL.",
                "notes_as": "টেষ্টিং পদত প্ৰথমে manual test design, তাৰ পিছত এটা automation tool আৰু মূল SQL চোৱা হয়।"},
     "skills": [["Software Testing", 0.9, True], ["Manual Testing", 0.8, True], ["Test Case Design", 0.7, True],
                ["Selenium", 0.7, False], ["SQL", 0.5, False], ["API Testing", 0.5, False], ["Jira", 0.5, False],
                ["Attention to Detail", 0.5, False], ["Unit Testing", 0.5, False], ["Java", 0.4, False],
                ["Python", 0.4, False], ["Agile", 0.4, False], ["Postman", 0.4, False]]},
    {"title_en": "Cybersecurity Analyst", "title_as": "চাইবাৰ সুৰক্ষা বিশ্লেষক", "role_family": "tech", "region": "IN",
     "config": {"weeks": 10, "signals": [PROJECTS, CERT, sig("ctf", "CTF or lab practice (TryHackMe, HackTheBox)", "CTF বা লেব অনুশীলন (TryHackMe, HackTheBox)", ["ctf", "tryhackme", "hackthebox"]), INTERN],
                "notes_en": "Security roles start with networking and Linux; show lab or CTF practice. Only test systems you are allowed to.",
                "notes_as": "সুৰক্ষা পদ networking আৰু Linux ৰে আৰম্ভ হয়; লেব বা CTF অনুশীলন দেখুৱাওক। কেৱল অনুমতি থকা ছিষ্টেমহে পৰীক্ষা কৰক।"},
     "skills": [["Cybersecurity", 0.9, True], ["Computer Networks", 0.8, True], ["Linux", 0.7, True], ["Network Security", 0.7, True],
                ["Ethical Hacking", 0.6, False], ["Operating Systems", 0.5, False], ["Wireshark", 0.5, False],
                ["SIEM", 0.5, False], ["Incident Response", 0.5, False], ["OWASP Top 10", 0.5, False],
                ["Python", 0.4, False], ["Cryptography", 0.4, False], ["Firewalls", 0.4, False]]},
    {"title_en": "Digital Marketing Executive", "title_as": "ডিজিটেল মাৰ্কেটিং এক্সিকিউটিভ", "role_family": "marketing", "region": "IN",
     "config": {"weeks": 6, "signals": [sig("portfolio", "a portfolio of campaigns or pages you ran", "আপুনি চলোৱা কেম্পেইন বা পেজৰ প'ৰ্টফ'লিঅ'", ["portfolio", "campaign", "instagram.com", "facebook.com", "behance"]),
                                        sig("google_cert", "a Google or HubSpot certificate", "এখন Google বা HubSpot প্ৰমাণপত্ৰ", ["skillshop", "google ads certif", "hubspot", "google analytics certif", "certif"]), INTERN],
                "notes_en": "Show one campaign or page you grew, with what you did and what changed.",
                "notes_as": "আপুনি বঢ়োৱা এটা কেম্পেইন বা পেজ দেখুৱাওক: কি কৰিলে আৰু কি সলনি হ'ল।"},
     "skills": [["Digital Marketing", 0.9, True], ["SEO", 0.8, True], ["Social Media Marketing", 0.8, True],
                ["Google Analytics", 0.7, False], ["Google Ads", 0.6, False], ["Content Writing", 0.6, False],
                ["Canva", 0.5, False], ["Email Marketing", 0.5, False], ["Copywriting", 0.5, False],
                ["Communication", 0.5, False], ["Microsoft Excel", 0.4, False], ["Assamese Language", 0.3, False]]},
    {"title_en": "Content Writer", "title_as": "কণ্টেণ্ট ৰাইটাৰ", "role_family": "marketing", "region": "IN",
     "config": {"weeks": 6, "signals": [sig("samples", "links to published writing samples", "প্ৰকাশিত লেখাৰ নমুনাৰ লিংক", ["medium.com", "blog", "portfolio", "published", "wordpress.com"]), CERT, INTERN],
                "notes_en": "Writers are hired on samples: keep three short pieces ready, ideally one in Assamese and one in English.",
                "notes_as": "লেখকক নমুনা চাই লোৱা হয়: তিনিটা চুটি লেখা সাজু ৰাখক, সম্ভৱ হ'লে এটা অসমীয়াত আৰু এটা ইংৰাজীত।"},
     "skills": [["Content Writing", 0.9, True], ["English Language", 0.8, True], ["Editing and Proofreading", 0.7, True],
                ["Research Skills", 0.6, False], ["SEO", 0.6, False], ["Copywriting", 0.6, False],
                ["Assamese Language", 0.5, False], ["Translation (Assamese-English)", 0.5, False],
                ["WordPress", 0.4, False], ["Social Media Marketing", 0.4, False], ["Time Management", 0.3, False]]},
    {"title_en": "Civil Engineer", "title_as": "চিভিল ইঞ্জিনিয়াৰ", "role_family": "core", "region": "IN",
     "config": {"weeks": 10, "signals": [INTERN, PROJECTS, sig("site", "site training or a site visit report", "ছাইট প্ৰশিক্ষণ বা ছাইট ভ্ৰমণৰ প্ৰতিবেদন", ["site", "pwd", "construction", "training"]), sig("gate", "a GATE attempt or score", "GATE পৰীক্ষাৰ চেষ্টা বা স্ক'ৰ", ["gate"])],
                "notes_en": "Core civil roles (PWD, contractors, consultancies) value site exposure, AutoCAD and estimation.",
                "notes_as": "চিভিলৰ কামত (PWD, ঠিকাদাৰ, পৰামৰ্শদাতা প্ৰতিষ্ঠান) ছাইটৰ অভিজ্ঞতা, AutoCAD আৰু estimation গুৰুত্বপূৰ্ণ।"},
     "skills": [["AutoCAD", 0.8, True], ["Structural Analysis", 0.8, True], ["Surveying", 0.7, True],
                ["Building Materials and Construction", 0.7, True], ["Estimation and Costing", 0.7, False],
                ["Concrete Technology", 0.6, False], ["STAAD.Pro", 0.5, False], ["Geotechnical Engineering", 0.5, False],
                ["Project Management", 0.5, False], ["Technical Report Writing", 0.4, False], ["Quality Control", 0.4, False],
                ["GIS", 0.3, False], ["GATE Preparation", 0.3, False]]},
    {"title_en": "Electrical Engineer", "title_as": "ইলেকট্ৰিকেল ইঞ্জিনিয়াৰ", "role_family": "core", "region": "IN",
     "config": {"weeks": 10, "signals": [INTERN, PROJECTS, sig("gate", "a GATE attempt or score", "GATE পৰীক্ষাৰ চেষ্টা বা স্ক'ৰ", ["gate"]), CERT],
                "notes_en": "Power utilities, PSUs and plants look for machines, power systems and safety; GATE matters for PSUs.",
                "notes_as": "বিদ্যুৎ প্ৰতিষ্ঠান, PSU আৰু প্লাণ্টত machines, power systems আৰু safety চোৱা হয়; PSU ৰ বাবে GATE গুৰুত্বপূৰ্ণ।"},
     "skills": [["Electrical Engineering Fundamentals", 0.9, True], ["Power Systems", 0.8, True], ["Electrical Machines", 0.8, True],
                ["PLC and SCADA", 0.6, False], ["Control Systems", 0.5, False], ["Instrumentation", 0.5, False],
                ["AutoCAD", 0.5, False], ["Electrical Safety", 0.5, False], ["MATLAB", 0.4, False],
                ["Renewable Energy", 0.4, False], ["Process Safety (HSE)", 0.3, False], ["GATE Preparation", 0.3, False]]},
    {"title_en": "Mechanical Engineer", "title_as": "মেকানিকেল ইঞ্জিনিয়াৰ", "role_family": "core", "region": "IN",
     "config": {"weeks": 10, "signals": [INTERN, PROJECTS, sig("gate", "a GATE attempt or score", "GATE পৰীক্ষাৰ চেষ্টা বা স্ক'ৰ", ["gate"]), CERT],
                "notes_en": "Plants and manufacturers look for thermodynamics, manufacturing and one CAD tool; refineries add safety.",
                "notes_as": "প্লাণ্ট আৰু উৎপাদন প্ৰতিষ্ঠানে thermodynamics, manufacturing আৰু এটা CAD tool বিচাৰে; শোধনাগাৰত safety ও লাগে।"},
     "skills": [["Mechanical Engineering Fundamentals", 0.9, True], ["Thermodynamics", 0.8, True], ["Manufacturing Processes", 0.7, True],
                ["AutoCAD", 0.7, True], ["Fluid Mechanics", 0.7, False], ["SolidWorks", 0.6, False],
                ["Production Engineering", 0.5, False], ["Quality Control", 0.5, False], ["CNC Machining", 0.4, False],
                ["ANSYS", 0.4, False], ["Process Safety (HSE)", 0.4, False], ["HVAC", 0.3, False], ["GATE Preparation", 0.3, False]]},
    {"title_en": "Bank Clerk (IBPS)", "title_as": "বেংক ক্লাৰ্ক (IBPS)", "role_family": "banking", "region": "IN",
     "config": {"weeks": 12, "signals": [MOCKS, sig("assamese", "Assamese reading and writing (local language test)", "অসমীয়া পঢ়া আৰু লিখা (স্থানীয় ভাষাৰ পৰীক্ষা)", ["assamese", "অসমীয়া"])],
                "notes_en": "IBPS Clerk tests quantitative aptitude, reasoning and English, plus a local language proficiency test. Check ibps.in for the current notification.",
                "notes_as": "IBPS Clerk ত quantitative aptitude, reasoning আৰু English ৰ লগতে স্থানীয় ভাষাৰ দক্ষতা পৰীক্ষা হয়। শেহতীয়া জাননীৰ বাবে ibps.in চাওক।"},
     "skills": [["Quantitative Aptitude", 0.9, True], ["Reasoning Ability", 0.9, True], ["English Language", 0.8, True],
                ["General Awareness", 0.7, True], ["Banking Awareness", 0.7, False], ["Computer Knowledge", 0.6, False],
                ["Current Affairs", 0.6, False], ["Data Interpretation", 0.5, False], ["Assamese Language", 0.5, False],
                ["Customer Service", 0.4, False], ["Typing Speed", 0.3, False]]},
    {"title_en": "SSC CGL", "title_as": "এছএছচি চিজিএল", "role_family": "govt", "region": "IN",
     "config": {"weeks": 12, "signals": [MOCKS, sig("newspaper", "a daily current-affairs habit", "দৈনিক সাম্প্ৰতিক ঘটনা পঢ়াৰ অভ্যাস", ["newspaper", "current affairs", "বাতৰি"])],
                "notes_en": "SSC CGL tests quantitative aptitude, reasoning, English and general awareness. Check ssc.gov.in for the current notification.",
                "notes_as": "SSC CGL ত quantitative aptitude, reasoning, English আৰু general awareness পৰীক্ষা হয়। শেহতীয়া জাননীৰ বাবে ssc.gov.in চাওক।"},
     "skills": [["Quantitative Aptitude", 0.9, True], ["Reasoning Ability", 0.9, True], ["English Language", 0.8, True],
                ["General Awareness", 0.8, True], ["Current Affairs", 0.6, False], ["Data Interpretation", 0.6, False],
                ["Computer Knowledge", 0.5, False], ["Indian Polity", 0.5, False], ["Indian History", 0.4, False],
                ["Indian Economy", 0.4, False], ["Time Management", 0.4, False]]},
    {"title_en": "Railway NTPC", "title_as": "ৰেলৱে এনটিপিচি", "role_family": "govt", "region": "IN",
     "config": {"weeks": 12, "signals": [MOCKS, sig("typing", "typing practice (needed for some posts)", "টাইপিং অনুশীলন (কিছুমান পদৰ বাবে লাগে)", ["typing", "wpm"])],
                "notes_en": "RRB NTPC tests mathematics, reasoning and general awareness; some posts add a typing test. Check the official RRB websites for current notices.",
                "notes_as": "RRB NTPC ত গণিত, reasoning আৰু general awareness পৰীক্ষা হয়; কিছুমান পদত typing test ও থাকে। শেহতীয়া জাননীৰ বাবে RRB ৰ চৰকাৰী ৱেবছাইট চাওক।"},
     "skills": [["Elementary Mathematics", 0.9, True], ["Reasoning Ability", 0.9, True], ["General Awareness", 0.9, True],
                ["General Science", 0.6, False], ["Current Affairs", 0.6, False], ["Computer Knowledge", 0.5, False],
                ["Indian History", 0.5, False], ["Indian Geography", 0.5, False], ["Indian Polity", 0.4, False],
                ["Typing Speed", 0.4, False], ["Mental Ability", 0.4, False]]},
    {"title_en": "School Teacher (TET / B.Ed)", "title_as": "বিদ্যালয়ৰ শিক্ষক (TET / B.Ed)", "role_family": "education", "region": "IN",
     "config": {"weeks": 12, "signals": [sig("bed", "a B.Ed or D.El.Ed (or enrolment)", "B.Ed বা D.El.Ed (বা নামভৰ্তি)", ["b.ed", "bed", "d.el.ed", "deled"]),
                                         sig("tet", "a TET attempt or qualification", "TET পৰীক্ষাৰ চেষ্টা বা উত্তীৰ্ণ", ["tet", "ctet"]),
                                         sig("teaching", "teaching practice or tutoring", "শিক্ষণ অনুশীলন বা টিউচন", ["teaching practice", "tutor", "taught", "internship"])],
                "notes_en": "Teaching posts usually need a B.Ed/D.El.Ed and a TET; Assam TET includes Assamese. Check the official education department notices.",
                "notes_as": "শিক্ষকৰ পদৰ বাবে সাধাৰণতে B.Ed/D.El.Ed আৰু TET লাগে; অসম TET ত অসমীয়া ভাষা থাকে। চৰকাৰী শিক্ষা বিভাগৰ জাননী চাওক।"},
     "skills": [["Child Development and Pedagogy", 0.9, True], ["Lesson Planning", 0.8, True], ["Communication", 0.7, True],
                ["Assamese Language", 0.7, False], ["Classroom Management", 0.7, False], ["English Language", 0.6, False],
                ["Assessment and Evaluation", 0.5, False], ["Educational Technology", 0.4, False],
                ["Inclusive Education", 0.4, False], ["Public Speaking", 0.4, False], ["Elementary Mathematics", 0.4, False],
                ["Environment and Ecology", 0.3, False]]},
    {"title_en": "Customer Support Executive (BPO)", "title_as": "গ্ৰাহক সহায় বিষয়া (BPO)", "role_family": "services", "region": "IN",
     "config": {"weeks": 4, "signals": [sig("languages", "the languages you can speak (Assamese, Hindi, English)", "আপুনি ক'ব পৰা ভাষা (অসমীয়া, হিন্দী, ইংৰাজী)", ["hindi", "assamese", "languages known", "ভাষা"]), INTERN],
                "notes_en": "Support roles test spoken communication and typing; Assamese plus Hindi or English helps for regional processes.",
                "notes_as": "সহায় সেৱাৰ পদত কথা কোৱাৰ দক্ষতা আৰু typing পৰীক্ষা হয়; আঞ্চলিক কামত অসমীয়াৰ লগতে হিন্দী বা ইংৰাজী সহায়ক।"},
     "skills": [["Communication", 0.9, True], ["English Communication", 0.8, True], ["Customer Service", 0.8, True],
                ["Computer Knowledge", 0.6, False], ["Typing Speed", 0.6, False], ["Hindi", 0.5, False],
                ["Assamese Language", 0.5, False], ["Problem Solving", 0.5, False], ["CRM Software", 0.5, False],
                ["Active Listening", 0.5, False], ["Adaptability", 0.4, False], ["Time Management", 0.4, False]]},
]


def main() -> None:
    sp, rp = SEEDS / "skills.json", SEEDS / "roles.json"
    skills = json.loads(sp.read_text(encoding="utf-8"))
    have = {s["en"] for s in skills}
    added = 0
    for en, as_, cat, rom, alt, res, review in S:
        if en in have:
            continue
        d = {"en": en, "as": as_, "cat": cat, "rom": rom, "alt": alt, "res": [list(r) for r in res]}
        if review:
            d["flag"] = "REVIEW_AS"
        skills.append(d)
        have.add(en)
        added += 1
    sp.write_text("[\n" + ",\n".join(json.dumps(s, ensure_ascii=False, separators=(",", ":")) for s in skills) + "\n]\n",
                  encoding="utf-8", newline="\n")
    roles = json.loads(rp.read_text(encoding="utf-8"))
    fam = {c["role_family"] for c in roles["scoring_configs"]}
    roles["scoring_configs"] += [c for c in CONFIGS if c["role_family"] not in fam]
    titles = {r["title_en"] for r in roles["roles"]}
    new_roles = [r for r in R if r["title_en"] not in titles]
    for r in new_roles:
        for name, _, _ in r["skills"]:
            assert name in have, f"{r['title_en']}: unknown skill {name}"
    roles["roles"] += new_roles
    rp.write_text(json.dumps(roles, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"skills: +{added} (total {len(skills)}); roles: +{len(new_roles)} (total {len(roles['roles'])})")


if __name__ == "__main__":
    main()
