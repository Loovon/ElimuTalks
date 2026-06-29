from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.utils.text import slugify
from forum.models import Category, Thread, Post
from blog.models import Article

User = get_user_model()

# ── Categories ────────────────────────────────────────────────────────────────
CATEGORY_NAMES = ['KCSE', 'CBC', 'Revision', 'Teachers', 'Parents']

# ── Users ─────────────────────────────────────────────────────────────────────
EXTRA_USERS = [
    {'username': 'amina_k',       'email': 'amina@elimutalks.local'},
    {'username': 'brian_otieno',  'email': 'brian@elimutalks.local'},
    {'username': 'grace_wambui',  'email': 'grace@elimutalks.local'},
    {'username': 'mr_kamau',      'email': 'kamau@elimutalks.local'},
    {'username': 'ms_achieng',    'email': 'achieng@elimutalks.local'},
    {'username': 'peter_mwangi',  'email': 'peter@elimutalks.local'},
    {'username': 'lucy_njeri',    'email': 'lucy@elimutalks.local'},
    {'username': 'samuel_omondi', 'email': 'samuel@elimutalks.local'},
]

# ── AI persona users (used by the agent to post on the forum) ─────────────────
AI_PERSONA_USERS = [
    {'username': 'TeacherAI',   'email': 'teacherai@elimutalks.ai'},
    {'username': 'LibrarianAI', 'email': 'librarianai@elimutalks.ai'},
    {'username': 'QuizAI',      'email': 'quizai@elimutalks.ai'},
    {'username': 'CommunityAI', 'email': 'communityai@elimutalks.ai'},
    {'username': 'StudentAI',   'email': 'studentai@elimutalks.ai'},
    {'username': 'ModeratorAI', 'email': 'moderatorai@elimutalks.ai'},
]

# ── Articles ──────────────────────────────────────────────────────────────────
SEED_ARTICLES = [
    {
        'title': 'The Complete KCSE Revision Roadmap for 2025',
        'author': 'mr_kamau',
        'content': (
            "Preparing for KCSE requires more than last-minute cramming — it demands a strategic, "
            "disciplined approach that begins months before the examination date.\n\n"
            "Start by auditing your subject performance. Identify which topics carry the most marks "
            "in each paper and prioritise them. Mathematics Paper 2, for instance, consistently tests "
            "statistics, matrices and transformations. If these are weak areas, dedicate at least three "
            "revision sessions per week to them.\n\n"
            "Build a weekly timetable that balances strong subjects (to maintain confidence) with weak "
            "subjects (to close gaps). A 6-day revision week — leaving Sunday for rest and light review "
            "— is sustainable and effective.\n\n"
            "Past papers are non-negotiable. Work through the last ten years of KCSE papers under timed "
            "conditions. After each paper, mark your work against the official marking scheme and log every "
            "mistake in a dedicated error journal. Revisit that journal weekly.\n\n"
            "Finally, form a small study group of three to five committed peers. Teaching a concept to "
            "someone else is the fastest way to expose your own understanding gaps. ElimuTalks discussion "
            "threads are an excellent supplement — search for your subject and join the conversation."
        ),
    },
    {
        'title': 'Understanding CBC: A Parent\'s Complete Guide',
        'author': 'ms_achieng',
        'content': (
            "The Competency-Based Curriculum (CBC) represents the most significant shift in Kenyan education "
            "in decades. For parents used to the 8-4-4 system, the change can feel disorienting. This guide "
            "breaks it down clearly.\n\n"
            "CBC measures what a learner can *do* with knowledge, not just what they can memorise. "
            "Assessments include projects, portfolios, group tasks and reflections — not solely end-of-term "
            "written exams. Your child's report will describe competencies: communication, critical thinking, "
            "creativity, citizenship and digital literacy.\n\n"
            "How can parents support CBC learning at home?\n\n"
            "First, engage with your child's portfolio regularly. Ask them to explain their projects to you — "
            "this reinforces learning and shows them their work is valued.\n\n"
            "Second, encourage practical exploration. If they are studying the environment, take a walk "
            "outdoors and discuss what they observe. CBC is designed to connect learning to real life.\n\n"
            "Third, communicate with their class teacher. CBC teachers assess continuously, so a brief "
            "monthly check-in gives you an accurate picture of progress — not just a once-a-term exam result.\n\n"
            "The transition takes patience, but CBC-trained learners will be better equipped for a rapidly "
            "changing world. Your engagement makes all the difference."
        ),
    },
    {
        'title': '7 Evidence-Based Study Techniques That Actually Work',
        'author': 'mr_kamau',
        'content': (
            "Not all study methods are equal. Decades of cognitive science research have identified "
            "techniques that produce durable learning — and many popular habits (like re-reading notes) "
            "are among the least effective.\n\n"
            "1. Spaced Repetition — Review material at increasing intervals. Study a topic today, revisit "
            "it in two days, then five days, then two weeks. Apps like Anki automate this.\n\n"
            "2. Active Recall — Close your notes and try to retrieve information from memory. Use flashcards, "
            "practice questions, or simply write everything you remember on a blank page.\n\n"
            "3. The Feynman Technique — Explain a concept as simply as possible, as if teaching a ten-year-old. "
            "Where you stumble, you have found a gap to fill.\n\n"
            "4. Interleaving — Mix topics within a study session rather than blocking one subject all day. "
            "This feels harder but produces stronger long-term retention.\n\n"
            "5. Elaborative Interrogation — Ask yourself 'why' and 'how' after every fact you study. "
            "Connecting new knowledge to existing understanding is powerful.\n\n"
            "6. Concrete Examples — For every abstract concept, find or create a real-world example. "
            "This is especially valuable for KCSE Sciences and Business Studies.\n\n"
            "7. Sleep and Exercise — Non-negotiable. Memory consolidation happens during sleep. "
            "Even a 20-minute walk improves focus and recall significantly."
        ),
    },
    {
        'title': 'Classroom Management Strategies for Active CBC Learning',
        'author': 'ms_achieng',
        'content': (
            "Managing a CBC classroom — where learners are encouraged to explore, question and collaborate "
            "— requires a different toolkit from the traditional teacher-centred approach.\n\n"
            "Establish clear routines for transitions. In an active learning classroom, movement between "
            "stations, group rotations and individual reflection time can become chaotic without consistent "
            "signals. A simple hand raise, a bell, or a countdown timer creates structure without stifling energy.\n\n"
            "Use visible learning objectives. Write the day's competency goal on the board in learner-friendly "
            "language: 'By end of today, I can explain how plants make food and draw the process.' "
            "Learners who understand the destination are more self-directed.\n\n"
            "Design groups intentionally. Mixed-ability groups work best for collaborative tasks; peer "
            "teaching benefits both the explainer and the listener. Rotate group membership monthly so "
            "learners build broad social and academic skills.\n\n"
            "Assessment should be continuous and low-stakes. Exit tickets — a single question answered "
            "on a slip of paper at the end of class — give you instant formative data without the anxiety "
            "of formal tests. Scan them in two minutes and adjust tomorrow's lesson accordingly."
        ),
    },
    {
        'title': 'How to Prepare for KCSE Mathematics Paper 1 and Paper 2',
        'author': 'mr_kamau',
        'content': (
            "Mathematics remains one of the most feared KCSE subjects, yet it is also one of the most "
            "rewarding to improve with targeted practice.\n\n"
            "Paper 1 tests procedural fluency: arithmetic, algebra, geometry, and mensuration. "
            "Every mark here is winnable with sufficient drill. Work through at least five past Paper 1s "
            "and track which question types you miss most. Common weak spots include: surds and indices, "
            "linear programming, and circle theorems.\n\n"
            "Paper 2 tests conceptual understanding: statistics, probability, matrices, transformations, "
            "and calculus. These topics require not just memorisation of formulae but understanding of "
            "when and why to apply them.\n\n"
            "Key strategies:\n\n"
            "Show all working. KCSE marking schemes award method marks even when the final answer is wrong. "
            "A learner who shows correct working but makes an arithmetic error can still earn 3 out of 4 marks.\n\n"
            "Use KNEC marking schemes religiously. Download them from the KNEC portal and study exactly "
            "what the examiner expects — the phrasing, the level of precision, the units required.\n\n"
            "Do not skip construction questions. Many learners avoid them but they are among the most "
            "straightforward marks in Paper 1 with a ruler, compass and sharp pencil."
        ),
    },
    {
        'title': 'Supporting Your Child Through KCSE Examination Stress',
        'author': 'grace_wambui',
        'content': (
            "KCSE examination stress is real and its effects on performance are significant. "
            "As parents, understanding the difference between productive pressure and debilitating anxiety "
            "— and knowing how to respond — is one of the most valuable things you can do.\n\n"
            "Productive pressure motivates action: your child studies harder, seeks help, and stays organised. "
            "Debilitating anxiety does the opposite: it causes avoidance, sleep disruption, and physical symptoms.\n\n"
            "Signs to watch for: sudden withdrawal from social activities, changes in eating or sleeping, "
            "irritability, or unexplained physical complaints (headaches, stomach aches) before study time.\n\n"
            "What helps:\n\n"
            "Keep home a safe space. Avoid interrogating your child about marks or comparing them to siblings "
            "or neighbours. Frame conversations around effort, not outcome.\n\n"
            "Ensure proper nutrition and sleep. A brain running on poor nutrition and sleep deprivation "
            "cannot consolidate memory. Exam season is not the time to cut corners on meals or rest.\n\n"
            "Celebrate small wins. Finished a past paper? Acknowledged. Mastered a difficult concept? Celebrated. "
            "Consistent small recognitions build the resilience that carries a learner through examination week."
        ),
    },
    {
        'title': 'A Teacher\'s Guide to Integrating Technology in the CBC Classroom',
        'author': 'ms_achieng',
        'content': (
            "Technology integration in CBC is not about replacing quality teaching — it is about amplifying it. "
            "The curriculum explicitly includes digital literacy as a core competency, which means every "
            "teacher is now, in some sense, a digital literacy educator.\n\n"
            "Start with what you have. Even a single school tablet or teacher's smartphone can transform "
            "a lesson when projected or shared. Use YouTube for short, high-quality explainer videos. "
            "Khan Academy (available offline via its app) covers Mathematics and Science comprehensively "
            "and is free.\n\n"
            "Collaborative documents using Google Docs (accessible on any browser) allow groups to co-author "
            "reports, essays and project plans in real time. This builds both writing skills and digital "
            "collaboration competency simultaneously.\n\n"
            "AI tutoring tools like ElimuTalks' own AI assistant can help learners get instant answers to "
            "subject questions outside school hours — reducing the pressure on teachers while maintaining "
            "learning momentum.\n\n"
            "The most important principle: technology should serve the learning objective, not drive it. "
            "Always start with the competency you want learners to develop, then ask whether a digital "
            "tool genuinely helps them get there faster or more deeply."
        ),
    },
]

# ── Threads ───────────────────────────────────────────────────────────────────
SEED_THREADS = [
    # KCSE
    {
        'category': 'KCSE', 'author': 'amina_k',
        'title': 'Best resources for KCSE Mathematics — share your favourites',
        'content': (
            "I'm sitting KCSE this November and Maths is my biggest worry. I've been using KLB textbooks "
            "and past papers from KNEC but I feel like I need more practice on Paper 2 topics, especially "
            "statistics and probability.\n\n"
            "Has anyone found particularly good resources — YouTube channels, apps, or notes — that helped "
            "them crack Paper 2? I'd love specific recommendations rather than general advice."
        ),
        'replies': [
            ('brian_otieno',
             "For Paper 2 I swear by the Longhorn revision books — the worked examples are much clearer than "
             "KLB. Also check out the 'KCSE Online' YouTube channel. They have full walkthroughs of past papers "
             "from 2015 to 2023. Huge help for statistics questions."),
            ('mr_kamau',
             "As a Mathematics teacher, I'd add: download the KNEC marking schemes for the last 10 years. "
             "Many learners practice questions without ever studying the marking scheme, then lose marks on "
             "phrasing and presentation. The marking scheme tells you exactly what the examiner wants."),
            ('amina_k',
             "Thank you both! I hadn't thought about the marking schemes that way. Going to download them tonight."),
            ('peter_mwangi',
             "Photomath app is excellent for checking your workings on algebra and calculus. It shows step-by-step "
             "solutions. Use it to understand where your method went wrong, not to cheat."),
        ],
    },
    {
        'category': 'KCSE', 'author': 'samuel_omondi',
        'title': 'How many hours should I be studying per day for KCSE?',
        'content': (
            "I've seen advice ranging from 6 hours to 12 hours a day and honestly it's overwhelming. "
            "Right now I'm doing about 5 hours after school and I'm exhausted by 9pm. Is that enough "
            "or should I be pushing harder? I have 8 subjects to cover."
        ),
        'replies': [
            ('ms_achieng',
             "Quality beats quantity every time. 5 focused hours with no phone, no distractions, using "
             "active recall and past papers — that will outperform 10 hours of passive re-reading. "
             "What matters more than the number of hours is what you do in those hours."),
            ('grace_wambui',
             "Also don't skip sleep trying to add extra study hours. Memory consolidation happens during sleep. "
             "I've seen learners study until 2am and underperform because they're exhausted during the exam. "
             "7-8 hours of sleep is part of your revision strategy."),
            ('brian_otieno',
             "I sat KCSE last year. Did 6 hours on school days, 8 on weekends. More important was being "
             "consistent — same schedule every day. Your brain starts to get into 'study mode' at the same "
             "time automatically."),
        ],
    },
    {
        'category': 'KCSE', 'author': 'lucy_njeri',
        'title': 'KCSE English Paper 3 — how to score high on the essay?',
        'content': (
            "I consistently score well in Paper 1 and Paper 2 but Paper 3 (Imaginative Composition and "
            "Essay based on set texts) is dragging my grade down. My essays are always described as "
            "'adequate but lacking depth'. How do I go from a C+ to an A in this paper?"
        ),
        'replies': [
            ('ms_achieng',
             "The key to Paper 3 is vocabulary range and paragraph structure. Examiners are looking for "
             "varied sentence openings, precise word choice, and clear topic sentences in each paragraph. "
             "Read two pages of a quality novel or newspaper every day and note down 5 words or phrases "
             "you can use in your own writing."),
            ('mr_kamau',
             "For the set text essay, always support every point with a specific quote or textual reference. "
             "General claims without evidence is exactly what earns 'adequate'. Show the examiner you know "
             "the text in detail."),
            ('lucy_njeri',
             "That's really actionable, thank you. I've been making general points without enough evidence. "
             "I'll start building a bank of quotes from the set texts this week."),
        ],
    },
    # CBC
    {
        'category': 'CBC', 'author': 'grace_wambui',
        'title': 'How to explain CBC assessments to grandparents who expect exam results',
        'content': (
            "My parents (my children's grandparents) keep asking 'what position did the child come?' "
            "and get confused and upset when I explain that CBC doesn't rank children by position. "
            "They see a portfolio and project reports and think the school isn't being rigorous enough.\n\n"
            "How do other parents handle this conversation? It's causing real tension in our household."
        ),
        'replies': [
            ('ms_achieng',
             "This is such a common challenge. I'd suggest reframing it around concrete skills rather than "
             "abstract 'competencies'. Instead of saying 'they got Exceeds Expectation in Communication', "
             "say 'the teacher says she can present her ideas confidently in front of the class and writes "
             "clear paragraphs'. That lands much better with an older generation."),
            ('mr_kamau',
             "Also acknowledge the grandparent's concern directly — they're worried the child isn't learning "
             "rigorously. Show them the actual portfolio content: the project reports, the experiments, "
             "the essays. When they see the depth of work, most are reassured."),
            ('amina_k',
             "My grandmother was the same way. We sat with her and went through my little brother's portfolio "
             "page by page. She was actually impressed once she understood what was in it. It just needed "
             "that face-to-face explanation."),
        ],
    },
    {
        'category': 'CBC', 'author': 'peter_mwangi',
        'title': 'CBC Grade 7 Integrated Science — is anyone else finding it challenging?',
        'content': (
            "My son is in Grade 7 and the Integrated Science strand has topics from Biology, Chemistry and "
            "Physics all combined. His teacher says this is by design but he is struggling to connect the "
            "concepts. The textbooks also feel quite dense for his age.\n\n"
            "Are other parents noticing this? Any supplementary resources that are helping?"
        ),
        'replies': [
            ('grace_wambui',
             "Yes! We had the same issue. CK-12 Foundation has free digital textbooks and interactive exercises "
             "for integrated science that are well-written and age-appropriate. They're American curriculum "
             "but the core science is the same."),
            ('ms_achieng',
             "From a teacher's perspective, the integration is deliberate — it reflects how science works in "
             "the real world. But I agree the transition can be hard. Encourage your son to ask 'how does this "
             "connect to real life?' for every concept. That is literally the CBC design philosophy."),
            ('brian_otieno',
             "YouTube channels like 'Science with Hazel' and 'Kurzgesagt' do excellent science explainers "
             "that connect concepts visually. A 10-minute video often unlocks what a textbook page couldn't."),
        ],
    },
    # Revision
    {
        'category': 'Revision', 'author': 'brian_otieno',
        'title': 'My complete KCSE revision timetable — feel free to copy and adapt',
        'content': (
            "I sat KCSE last year and scored a B+ (plain). Here is the exact timetable I used in the final "
            "three months. I'm sharing it because I wish someone had shared theirs with me.\n\n"
            "Monday: Mathematics (2hrs) + English (1.5hrs) + Kiswahili (30min review)\n"
            "Tuesday: Biology (2hrs) + Chemistry (1.5hrs)\n"
            "Wednesday: Physics (2hrs) + Geography (1.5hrs)\n"
            "Thursday: History (2hrs) + Business Studies (1.5hrs)\n"
            "Friday: Full past paper in one subject (timed, exam conditions)\n"
            "Saturday: Mark Friday's paper against marking scheme + weak topic deep dive\n"
            "Sunday: Light review of the week's notes + rest\n\n"
            "The most important rule: past papers under timed, exam conditions. Not open-book. "
            "If you can't replicate the exam environment, you won't know where you actually stand."
        ),
        'replies': [
            ('amina_k',
             "This is gold. Thank you for sharing. One question — how did you handle subjects you were "
             "really weak in? Did you give them more time than this schedule shows?"),
            ('brian_otieno',
             "Yes. For Chemistry (my weakest), I added an extra 45 minutes on Tuesday mornings before school "
             "and joined a small group that met on Wednesday evenings. The group sessions were invaluable — "
             "explaining organic chemistry to others helped me understand it myself."),
            ('samuel_omondi',
             "Saving this thread. The 'teach others' principle is something I've read about but never actually "
             "tried. Going to propose a small study group to my classmates this week."),
            ('peter_mwangi',
             "I'll add: don't wait until you've 'finished' a topic to do past paper questions on it. "
             "Doing questions on topics you're still learning accelerates the learning significantly."),
        ],
    },
    {
        'category': 'Revision', 'author': 'lucy_njeri',
        'title': 'Spaced repetition for KCSE — has anyone tried it?',
        'content': (
            "I've been reading about spaced repetition and the Anki flashcard app. The research seems "
            "compelling but I'm not sure how to apply it to KCSE subjects, especially History and CRE "
            "which require long essay answers, not just facts.\n\n"
            "Has anyone used spaced repetition for humanities subjects? How do you structure the flashcards?"
        ),
        'replies': [
            ('mr_kamau',
             "For essay-based subjects, use Anki differently: put a question on the front like "
             "'Explain three causes of the Mau Mau rebellion' and on the back write your key points as bullet "
             "points, not a full essay. You're drilling the structure and key evidence, not memorising essays "
             "word for word."),
            ('grace_wambui',
             "I used Anki for Biology definitions and it was transformative. For CRE I made cards with the "
             "key Bible verse references on one side and the teaching on the other. KCSE CRE questions "
             "almost always want you to reference scripture."),
            ('lucy_njeri',
             "That's a clever way to adapt it. Making cards for essay structures rather than full essays "
             "makes total sense. Going to set this up tonight."),
        ],
    },
    # Teachers
    {
        'category': 'Teachers', 'author': 'mr_kamau',
        'title': 'Classroom management strategies that actually work for large CBC classes',
        'content': (
            "I teach Grade 8 Integrated Science with 52 learners per class. CBC expects group work, "
            "projects and differentiated activities but with that class size it often feels impossible "
            "to manage meaningfully.\n\n"
            "I've tried: stations rotation (chaotic), silent group work (oxymoron), and whole-class "
            "instruction (boring and kills the CBC spirit). What are other teachers doing that genuinely works?"
        ),
        'replies': [
            ('ms_achieng',
             "52 learners is genuinely hard. What has worked for me in similar conditions: "
             "designate two or three 'table leaders' per group who are responsible for collecting materials, "
             "managing noise, and reporting progress. This distributes the management load and builds "
             "leadership competency simultaneously."),
            ('brian_otieno',
             "Not a teacher but a former student — the teachers who managed large classes best in my school "
             "used clear visual signals. A hand raised meant silence within 10 seconds (class culture you "
             "build from day one). That saves enormous time across a lesson."),
            ('mr_kamau',
             "The table leader idea is excellent and I hadn't framed it as a leadership competency before — "
             "that's actually brilliant for CBC portfolios too. Trying this Monday."),
            ('samuel_omondi',
             "My sister is a teacher and she uses a 'parking lot' — a piece of chart paper on the wall "
             "where learners stick post-it questions they don't want to interrupt the class for. She addresses "
             "them at the end of the lesson or in written form. Cuts interruptions significantly."),
        ],
    },
    {
        'category': 'Teachers', 'author': 'ms_achieng',
        'title': 'How are you doing continuous assessment without drowning in marking?',
        'content': (
            "CBC continuous assessment is philosophically right but practically punishing. I'm doing "
             "formative assessments, projects, peer assessments, portfolios AND end-of-strand assessments "
             "for four classes of 45 learners each. I'm marking every evening and every weekend.\n\n"
            "Is anyone doing this sustainably? What have you cut without compromising quality?"
        ),
        'replies': [
            ('mr_kamau',
             "Peer marking with clear rubrics has been my answer. I design a simple rubric (3-4 criteria, "
             "3 levels each), train the learners to use it with two practice examples, then they mark each "
             "other's work. I spot-check 20% of the marking. It's 80% as accurate as my own marking and "
             "develops their metacognition."),
            ('grace_wambui',
             "As a parent, I actually prefer peer assessment when it's done well — my child learns to "
             "evaluate quality, not just produce it. Don't feel guilty about using it."),
            ('ms_achieng',
             "The rubric design upfront is the investment that saves time later. I've been creating rubrics "
             "on the fly which defeats the purpose. Going to spend this holiday building a bank of reusable rubrics."),
        ],
    },
    # Parents
    {
        'category': 'Parents', 'author': 'grace_wambui',
        'title': 'What screen time rules work for teenage KCSE candidates?',
        'content': (
            "My Form 4 daughter is on her phone for hours every day — YouTube, TikTok, WhatsApp. "
            "Every time I try to enforce limits we fight about it. She argues that some of her content "
            "is 'educational' (some probably is) but it's clearly also a significant distraction.\n\n"
            "What screen time approaches have other parents of teenagers found that don't destroy the "
            "parent-child relationship?"
        ),
        'replies': [
            ('peter_mwangi',
             "The negotiated contract approach worked in our house. Sit down together and agree on the rules — "
             "don't impose them. We agreed: phone in the kitchen from 6-8pm (homework hours), unlimited after "
             "that until 9pm. She owns the agreement, so she enforces it herself more often than not."),
            ('ms_achieng',
             "From a teacher's perspective: many learners genuinely are using YouTube productively (past paper "
             "walkthroughs, revision channels). The issue is usually the transition from productive to "
             "entertainment content. Apps like YouTube's 'Supervised' mode or Digital Wellbeing timers can "
             "help set boundaries that feel less adversarial than parental confiscation."),
            ('amina_k',
             "I'm the teenager here — honestly the best thing my parents did was ask me to show them what "
             "I was watching rather than just banning it. When you're involved and curious rather than "
             "suspicious, it changes the dynamic completely."),
            ('grace_wambui',
             "Amina that's a really mature perspective and actually quite convicting. I've been treating "
             "it as a battle rather than a conversation. Going to try that this evening."),
        ],
    },
    {
        'category': 'Parents', 'author': 'peter_mwangi',
        'title': 'Private tutor vs study group — what has worked for your child?',
        'content': (
            "My son is in Form 3 and struggling in Physics and Chemistry. I'm considering hiring a "
            "private tutor but it's expensive and I'm not sure whether a well-run study group with "
            "his peers might be more effective (and cheaper).\n\n"
            "What are parents' experiences with both approaches? Are private tutors worth the cost for "
            "KCSE sciences specifically?"
        ),
        'replies': [
            ('mr_kamau',
             "As a science teacher: a good private tutor is excellent for specific, targeted gaps — "
             "say, a learner who simply cannot understand ionic bonding. But tutors can create dependency "
             "if not managed well. A strong study group with peer teaching builds the independent thinking "
             "that the exam actually tests."),
            ('brian_otieno',
             "I didn't have a tutor and my study group of four was the most valuable thing I did. We met "
             "three times a week and took turns teaching topics to each other. By the time KCSE arrived "
             "I had explained every key topic at least twice. Nothing cements knowledge like teaching it."),
            ('samuel_omondi',
             "My parents hired a tutor for me in Form 3 and it helped enormously in the short term. "
             "Looking back, what made it work was that the tutor focused on teaching me HOW to study "
             "the subject, not just covering content. Ask the tutor upfront: 'Will you teach him study "
             "strategies or just cover content?' The answer tells you a lot."),
        ],
    },
]


class Command(BaseCommand):
    help = 'Seed rich initial data for ElimuTalks: categories, users, threads, posts, and articles.'

    def handle(self, *args, **options):
        # ── Admin ──────────────────────────────────────────────────────────
        admin, created = User.objects.get_or_create(
            username='admin',
            defaults={'email': 'admin@elimutalks.local', 'is_staff': True, 'is_superuser': True}
        )
        if created:
            admin.set_password('adminpass123')
            admin.save()
            self.stdout.write(self.style.SUCCESS('Created admin (password: adminpass123)'))
        else:
            self.stdout.write(self.style.NOTICE('Admin already exists.'))

        # ── Core users ─────────────────────────────────────────────────────
        user_objects = {}
        for u in EXTRA_USERS:
            obj, created = User.objects.get_or_create(
                username=u['username'],
                defaults={'email': u['email']}
            )
            if created:
                obj.set_password('pass1234')
                obj.save()
            user_objects[u['username']] = obj

        # ── AI persona users ────────────────────────────────────────────────
        for u in AI_PERSONA_USERS:
            obj, created = User.objects.get_or_create(
                username=u['username'],
                defaults={'email': u['email'], 'is_active': True}
            )
            if created:
                obj.set_unusable_password()
                obj.save()
        self.stdout.write(self.style.SUCCESS(
            f'Seeded {len(user_objects)} community users + {len(AI_PERSONA_USERS)} AI persona users.'
        ))

        # ── Categories ─────────────────────────────────────────────────────
        for name in CATEGORY_NAMES:
            Category.objects.get_or_create(name=name, defaults={'slug': slugify(name)})
        self.stdout.write(self.style.SUCCESS('Seeded categories.'))

        # Convenience fallbacks
        student = user_objects.get('amina_k') or User.objects.filter(username='amina_k').first()
        teacher = user_objects.get('mr_kamau') or User.objects.filter(username='mr_kamau').first()

        # ── Articles ───────────────────────────────────────────────────────
        for data in SEED_ARTICLES:
            author = user_objects.get(data['author'], teacher)
            slug = slugify(data['title'])
            Article.objects.get_or_create(
                slug=slug,
                defaults={'title': data['title'], 'author': author, 'content': data['content']}
            )
        self.stdout.write(self.style.SUCCESS(f'Seeded {len(SEED_ARTICLES)} articles.'))

        # ── Threads + Posts ────────────────────────────────────────────────
        threads_created = 0
        posts_created = 0
        for data in SEED_THREADS:
            category = Category.objects.get(name=data['category'])
            author   = user_objects.get(data['author'], student)
            slug     = slugify(data['title'])

            # Ensure slug uniqueness
            base_slug = slug
            counter   = 1
            while Thread.objects.filter(slug=slug).exclude(
                title=data['title']
            ).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1

            thread, t_created = Thread.objects.get_or_create(
                slug=slug,
                defaults={
                    'category': category,
                    'title':    data['title'],
                    'author':   author,
                }
            )
            if t_created:
                threads_created += 1
                op = Post.objects.create(thread=thread, author=author, content=data['content'])
                posts_created += 1

                for reply_username, reply_content in data.get('replies', []):
                    reply_author = user_objects.get(reply_username, student)
                    Post.objects.create(
                        thread=thread,
                        author=reply_author,
                        content=reply_content,
                    )
                    posts_created += 1

        self.stdout.write(self.style.SUCCESS(
            f'Seeded {threads_created} threads and {posts_created} posts.'
        ))
        self.stdout.write(self.style.SUCCESS('✓ ElimuTalks seed data complete.'))
