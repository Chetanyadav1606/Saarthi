"""
Comprehensive Engineering College Admission Knowledge Base.
Covers CET, JEE, CAP rounds, spot rounds, counseling, eligibility,
documents, fees, scholarships, hostel, academics, placements,
mentor system, and college workflows.

Each entry has question, answer, and category for ChromaDB ingestion.
"""

ADMISSION_KNOWLEDGE_BASE = [
    # ==========================================
    # CET ADMISSION PROCESS
    # ==========================================
    {
        "question": "How does CET admission work?",
        "answer": "CET (Common Entrance Test) admission process: 1) Register for the state CET exam conducted by the competent authority between January-March. 2) CET score determines your merit rank. 3) Participate in CAP (Centralized Admission Process) rounds held in June-July. 4) Fill in your branch and college preferences online. 5) Based on your rank and preferences, you'll be allotted a seat. 6) Confirm your seat by reporting to the allotted college with original documents within the deadline. 7) CET admissions typically cover 60-70% of total seats in government and government-aided engineering colleges.",
        "category": "admission",
    },
    {
        "question": "When is the CET exam conducted?",
        "answer": "CET exam schedule: 1) Application forms released: January-February. 2) Last date to apply: March. 3) Exam date: Typically April-May. 4) Result declaration: May-June. 5) CAP rounds: June-July. 6) College reporting: July-August. The exact dates vary each year. Check the official CET website for the current year's schedule. Late applications are generally not accepted, so apply before the deadline.",
        "category": "admission",
    },
    {
        "question": "What is the CET exam pattern?",
        "answer": "CET exam pattern: 1) Total marks: 200 (Physics 70, Chemistry 70, Mathematics 60). 2) Duration: 3 hours. 3) Question type: Multiple Choice Questions (MCQs). 4) Marking scheme: +1 for each correct answer, no negative marking. 5) The syllabus is based on the state board 12th standard curriculum (Physics, Chemistry, Mathematics). 6) Some states also offer Biology as an option for pharmacy/agriculture courses. 7) The exam is conducted online (computer-based test) at designated centers across the state.",
        "category": "admission",
    },
    {
        "question": "How is the CET merit list prepared?",
        "answer": "CET merit list preparation: The competent authority calculates a composite score based on your CET marks (50% weightage) and your 12th board PCM percentage (50% weightage). This 50:50 formula determines your final merit rank. Students are ranked in descending order of their composite score. In case of a tie, the following criteria are used in order: 1) Higher marks in Mathematics. 2) Higher marks in Physics. 3) Higher aggregate PCM score in 12th. 4) Older candidate gets priority. Your final merit rank is printed on your scorecard and used for CAP round seat allocation.",
        "category": "admission",
    },
    {
        "question": "What is the CET cutoff for Computer Engineering?",
        "answer": "CET cutoff for Computer Engineering varies by college and category. General estimates for top colleges: 1) Top government colleges (COEP, PICT, VJTI): 98-99.9 percentile. 2) Good autonomous colleges: 95-98 percentile. 3) Average colleges: 85-95 percentile. 4) Category-wise: SC/ST cutoffs are lower (typically 50-80 percentile depending on college). 5) OBC cutoffs: Usually 5-10 percentile below General. Cutoffs also depend on home university quota and type of college. Check the previous year's CAP round cutoff tables available on the official CET website for precise numbers.",
        "category": "admission",
    },
    {
        "question": "Can I get direct admission without CET?",
        "answer": "Yes, there are several ways to get admission without CET: 1) JEE Main score - accepted by autonomous institutes, NITs, and some private colleges. 2) Management quota - 15-30% seats in private colleges where admission is based on 12th PCM marks. 3) NRI quota - if you or your sponsor has NRI status. 4) Institute-level entrance tests - some private colleges conduct their own exams. 5) Direct merit-based admission - some colleges admit based purely on 12th percentage. Note: Government and government-aided college seats require CET or JEE scores as mandated by the state.",
        "category": "admission",
    },
    {
        "question": "What is the fee for CET application?",
        "answer": "CET application fee for most states: 1) General category: ₹800-1000. 2) OBC / EWS: ₹600-800. 3) SC / ST / PwD: ₹400-500. 4) Fees are payable online through the CET portal (net banking, card, UPI). 5) Application fee includes: Exam fee + one city preference. 6) Additional center preference: ₹100-200 extra per center choice. 7) Fee once paid is non-refundable except in special cancellation cases. 8) Late application fee: Usually double the regular fee. Always check the current year's information brochure for exact fees.",
        "category": "fee",
    },
    {
        "question": "What is the difference between CET and JEE?",
        "answer": "Key differences between CET and JEE: 1) CET is a state-level exam (e.g., MHT-CET for Maharashtra, KCET for Karnataka, GUJCET for Gujarat). JEE Main is a national-level exam. 2) CET covers state board syllabus mostly; JEE covers CBSE + competitive syllabus (more difficult). 3) CET has 200 marks (no negative marking). JEE Main has 300 marks (negative marking for wrong answers). 4) CET score is used for state college admissions. JEE Main is used for NITs, IIITs, GFTIs, and some state colleges. 5) CET is typically easier than JEE Main. 6) Many students take both exams to increase their admission options. 7) Some states accept JEE scores directly for state quota seats.",
        "category": "admission",
    },
    {
        "question": "What is the JEE Main qualifying cutoff?",
        "answer": "JEE Main qualifying cutoff varies by category: 1) General: Minimum 80-90 percentile (around 60-70 marks out of 300) to qualify for JEE Advanced. 2) OBC-NCL: 70-80 percentile. 3) SC: 60-70 percentile. 4) ST: 50-60 percentile. 5) PwD: Same as category. For NIT/IIIT/GFTI admission through JEE Main, the score required is much higher: 1) Computer Science in top NITs: 99+ percentile. 2) Mechanical in NITs: 95+ percentile. 3) Civil in NITs: 90+ percentile. JEE Main qualifying cutoff changes every year depending on the number of applicants and exam difficulty.",
        "category": "admission",
    },
    # ==========================================
    # JEE & CAP ROUNDS
    # ==========================================
    {
        "question": "How do CAP rounds work?",
        "answer": "CAP (Centralized Admission Process) rounds: 1) Multiple rounds of seat allotment - usually 3-4 rounds + spot round. 2) You must fill in your college and branch preferences before the first round. 3) Round 1: Based on your merit rank and preferences, you receive a provisional seat allotment. 4) You can either: 'Accept' the seat (and report to college), 'Accept and Upgrade' (keep current seat, hope for better in next round), or 'Reject' (opt out of further rounds). 5) Round 2: Seat allotment is updated if a better option becomes available. 6) Round 3 and 4: Further refinements. 7) After final round: Report to the allotted college with documents. 8) If you don't report, you lose the seat and may face a penalty.",
        "category": "admission",
    },
    {
        "question": "Can I change my branch after CAP round?",
        "answer": "Branch change after CAP round: 1) Internal branch change is possible in some colleges after the first year based on CGPA. 2) Criteria: Minimum 8.5-9.0 CGPA in the first year (varies by college). 3) Branch change is not guaranteed - depends on vacancy in the target branch. 4) Some colleges charge a fee for branch change. 5) Lateral shift: Typically allowed after 2 semesters (end of first year). 6) Cannot change from a higher-demand branch to lower-demand branch in most cases. 7) Spot round option: During spot rounds, you can change your branch if seats are available and you meet the cutoff. 8) Management quota students may have different branch change rules (usually stricter).",
        "category": "admission",
    },
    {
        "question": "What are spot rounds?",
        "answer": "Spot rounds are the final stage of engineering admission after all CAP rounds are completed: 1) Purpose: Fill remaining vacant seats in colleges. 2) Eligibility: Candidates who did not get a seat in CAP rounds or want to upgrade from their current allotment. 3) Process: Usually conducted physically at the college or online through the admission portal. 4) First come, first served - candidates are allotted seats in order of merit as they report. 5) Cutoffs are generally lower than CAP rounds. 6) Spot rounds happen in August-September after the academic year has started. 7) Documents must be carried in original for immediate verification. 8) Fee must be paid on the spot. 9) Some colleges conduct multiple spot rounds over 2-3 weeks until all seats fill.",
        "category": "admission",
    },
    # ==========================================
    # ELIGIBILITY
    # ==========================================
    {
        "question": "What is the minimum percentage required in 12th for engineering?",
        "answer": "Minimum 12th percentage required for engineering: 1) General category: Minimum 45% aggregate in Physics, Chemistry, and Mathematics (PCM). 2) Reserved categories (SC/ST/OBC/PwD): Minimum 40% aggregate in PCM. 3) Many top colleges require 60%+ PCM aggregate even for the general category. 4) Diploma holders: Minimum 45% in diploma for lateral entry to second year. 5) For CET admissions: You need to pass 12th with PCM as core subjects from a recognized board. 6) For JEE Main admissions: Minimum 75% in 12th (65% for SC/ST) OR be in the top 20 percentile of your board is required for NITs/IIITs. 7) Management quota: Minimum 45% PCM (same minimum standard but no entrance exam required).",
        "category": "admission",
    },
    {
        "question": "What is the eligibility for 10th marks in engineering admission?",
        "answer": "10th marks eligibility for engineering: 1) Most engineering colleges require minimum 35-40% in 10th (passing marks). 2) 10th marks are NOT used for engineering merit calculation directly. 3) However, 10th marksheet is required as a document: For date of birth verification. To calculate the gap if any between 10th and 12th. 4) Some colleges ask for 10th transcript as part of the application. 5) For scholarship eligibility, 10th marks above 85% may qualify you for merit-based scholarships. 6) CET and JEE primarily use: 12th PCM marks and entrance exam scores. 7) Key requirement: 10th should be from a recognized board (CBSE, ICSE, State Board, etc.) with at least 4-5 subjects including Mathematics and Science.",
        "category": "admission",
    },
    {
        "question": "Can diploma holders get lateral entry engineering admission?",
        "answer": "Yes, diploma holders can get lateral entry (direct second year admission) in engineering: 1) Eligibility: Minimum 45% aggregate in 3-year diploma in Engineering/Technology from a recognized board (40% for reserved categories). 2) Entrance Exam: Most states conduct a separate Lateral Entry CET for diploma holders. 3) Duration: Direct entry to second year (SY) - total 3 years to complete BE/BTech. 4) Branch change: Lateral entry students must continue in the same branch as their diploma specialization. 5) No entrance exam needed for some management quota lateral entry seats. 6) Seats: Usually 10-20% of total intake is reserved for lateral entry. 7) Admission Process: Separate application, separate merit list, separate CAP round. 8) Degree: Same BTech/BE degree as regular students.",
        "category": "admission",
    },
    {
        "question": "How does category-based eligibility work?",
        "answer": "Category-based eligibility for engineering: 1) Categories: General (Open), OBC (Non-Creamy Layer), SC (Scheduled Caste), ST (Scheduled Tribe), EWS (Economically Weaker Section), VJ/DT (Vimukta Jati/Denotified Tribes), NT (Nomadic Tribes), SBC (Special Backward Category), PwD (Person with Disability). 2) Seat Reservation: General - 50%, OBC - 27%, SC - 13%, ST - 7%, EWS - 10% (varies by state). 3) Eligibility relaxation: Reserved category students get 5% relaxation in minimum PCM percentage (40% instead of 45%). 4) Fee concession: Reserved category students get full or partial fee waivers. 5) Documents needed: Valid caste certificate, non-creamy layer certificate for OBC, validity/income certificate for EWS. 6) Reservation is based on the student's category, not the parents' income alone. 7) Inter-state reservation: Some states reserve seats for students from other states (e.g., 15% AIQ quota).",
        "category": "admission",
    },
    {
        "question": "What is EWS reservation and who qualifies?",
        "answer": "EWS (Economically Weaker Section) reservation: 1) 10% reservation for General category students from economically weaker families. 2) Eligibility criteria for 2024-25: Annual family income less than ₹8 lakh. Family should NOT own more than 5 acres of agricultural land. Family should NOT own a residential flat of 1000 sq ft or more. Family should NOT own a residential plot of 100 sq yards or more in a notified municipality. 3) Income includes: Salary, business income, agricultural income, and all other sources. 4) Documents needed: EWS certificate issued by a competent government authority (Tehsildar/District Magistrate). 5) Important: EWS is only for General category - OBC/SC/ST candidates are not eligible for EWS. 6) Certificate must be for the current financial year. 7) EWS candidates get the same fee concessions as reserved categories in government colleges.",
        "category": "admission",
    },
    # ==========================================
    # DOCUMENTS
    # ==========================================
    {
        "question": "What documents are required for engineering admissions?",
        "answer": "Complete list of required documents for engineering admission (keep originals + 3 sets of photocopies): 1) 10th Marksheet and Passing Certificate. 2) 12th Marksheet and Passing Certificate (or equivalent). 3) CET/JEE Scorecard. 4) Domicile Certificate (for state quota eligibility). 5) Caste/Category Certificate (if SC/ST/OBC/EWS). 6) Non-Creamy Layer Certificate (for OBC candidates - must be current year). 7) Income Certificate (for fee concession/scholarship). 8) Aadhaar Card + PAN Card. 9) Transfer Certificate / School Leaving Certificate from last institution. 10) Migration Certificate (if from a different board). 11) 6-8 Passport-size photographs (white background, recent). 12) Gap Certificate if there is a gap in education. 13) Anti-Ragging Affidavit (online + notarized copy). 14) Physical Fitness / Medical Certificate from a registered medical practitioner. 15) Blood Group Report. 16) Bank Account details for scholarship/fee refund.",
        "category": "document",
    },
    {
        "question": "What is a domicile certificate?",
        "answer": "A Domicile Certificate is proof that you have been residing in a particular state for a specified period. For engineering admissions: 1) Purpose: Establishes eligibility for state quota seats (65-85% seats reserved for state domicile holders). 2) How to get: Apply to the local Tehsildar / SDM office with proof of residence for the last 10-15 years. 3) Documents needed: Birth certificate, school leaving certificates, parent's domicile, ration card, voter ID, Aadhaar, residence proof. 4) Processing time: 15-30 days typically. 5) For students who studied 10th and 12th in the state: Can apply based on school certificates. 6) For children of government employees transferred across states: Special provision - the mother's/father's domicile applies. 7) Validity: Lifetime - once obtained, it does not expire. 8) Online application: Most states allow domicile application through e-District portals.",
        "category": "document",
    },
    {
        "question": "How do I get a caste certificate for admission?",
        "answer": "To get a caste certificate for engineering admission: 1) Visit the local Tehsildar office or apply online through the state's e-District portal. 2) Documents needed: Application form, proof of residence, school leaving certificate showing caste, parent's caste certificate (if available), birth certificate, Aadhaar card, passport-size photos. 3) For SC/ST: Certificate should mention 'Scheduled Caste' or 'Scheduled Tribe' specifically. 4) For OBC: You also need a Non-Creamy Layer (NCL) certificate valid for admission purposes. 5) OBC certificate must be from the central or state list (ensure your caste is in the relevant list). 6) Processing time: 15-30 days for SC/ST, 21-45 days for OBC. 7) Validity: Caste certificates issued by competent authorities have no expiry. 8) Certificate language: Should be in English or Hindi for admission purposes; get a translated copy if needed. 9) Reserved category students: If you don't submit a valid caste certificate, you'll be considered under General category.",
        "category": "document",
    },
    {
        "question": "What is a non-creamy layer certificate?",
        "answer": "Non-Creamy Layer (NCL) Certificate for OBC candidates: 1) Purpose: Proves that the OBC candidate's family income is below the 'creamy layer' threshold, making them eligible for OBC reservation benefits in education and government jobs. 2) Income limit (2024-25): Annual family income from all sources should be less than ₹8 lakh. 3) Income sources considered: Salary, agricultural income, business income, rental income, etc. 4) Who issues: Tehsildar / SDM / Deputy Commissioner of the district. 5) Validity: Usually valid for one financial year (April-March) - you need a new one each admission cycle. 6) Documents needed: Income proof of parents (salary slips, IT returns, Form 16, bank statements), current OBC caste certificate, residence proof. 7) Important: Even if your caste is in the OBC list, without an NCL certificate, you will be treated as a General category candidate. 8) Processing time: 30-45 days - apply well before the admission deadline.",
        "category": "document",
    },
    {
        "question": "What documents are needed for scholarship applications?",
        "answer": "Documents required for engineering scholarship applications: 1) Domicile Certificate (state residence proof). 2) Caste Certificate (SC/ST/OBC as applicable). 3) Income Certificate of parents (from Tehsildar, below ₹1-8 lakh depending on the scheme). 4) Previous year's marksheets (10th, 12th, and current year). 5) CET/JEE scorecard. 6) Admission fee receipt. 7) Bank account details (Aadhaar-linked account preferred). 8) Aadhaar Card (mandatory for most government scholarships). 9) Passport-size photo. 10) Hostel fee receipt (if applying for hostel scholarship). 11) Anti-ragging affidavit. 12) Scholarship application form (filled online through portals like: OBC/SC/ST Scholarship Portal, National Scholarship Portal (NSP), Post-Matric Scholarship Scheme, EBC Scholarship Scheme, Minority Scholarship Scheme). Deadline for most scholarship applications: September-October each year. Apply early to avoid last-minute issues.",
        "category": "document",
    },
    # ==========================================
    # FEE & PAYMENT
    # ==========================================
    {
        "question": "What is the typical fee structure for engineering?",
        "answer": "Typical engineering fee structure in India: 1) Government colleges (government quota): ₹30,000 - ₹1,50,000 per year depending on state and college. 2) Government-aided private colleges: ₹50,000 - ₹1,20,000 per year. 3) Autonomous private colleges (management quota): ₹1,50,000 - ₹3,00,000 per year. 4) Premium private colleges: ₹3,00,000 - ₹8,00,000 per year. 5) NITs: ₹1,40,000 - ₹2,00,000 per year. 6) IIITs: ₹2,00,000 - ₹4,00,000 per year. 7) NRI quota: $3,000 - $5,000 per year (approximately ₹2-5 lakh). Additional fees: Caution deposit (one-time, refundable): ₹5,000 - ₹15,000. Development/Infrastructure fee: ₹5,000 - ₹25,000 per year. Laboratory fee: ₹2,000 - ₹10,000 per year. Library fee: ₹1,000 - ₹5,000 per year. Examination fee: ₹2,000 - ₹5,000 per semester. Hostel + Mess: ₹40,000 - ₹80,000 per year. Transport: ₹10,000 - ₹25,000 per year. Total Annual Cost (tuition + hostel + other): Government quota: ₹1-2 lakh/year. Management quota: ₹2.5-4.5 lakh/year. Premium institutes: ₹5-10 lakh/year.",
        "category": "fee",
    },
    {
        "question": "What payment methods are accepted?",
        "answer": "Saarthi accepts the following payment methods: 1) Online Payment: Credit Card (Visa, Mastercard, RuPay, Amex). Debit Card (all major banks). Net Banking (all major banks - SBI, HDFC, ICICI, Axis, etc.). UPI (Google Pay, PhonePe, Paytm, BHIM). 2) Wallets: Paytm Wallet, Amazon Pay, Google Pay Balance. 3) Bank Transfer/IMPS/NEFT: For large amounts, you can transfer directly to the college bank account. 4) Demand Draft: DD in favor of the college (payable at the college city). 5) Cash: At the college accounts counter (limited to certain fees). Fee payment deadline extension: Available in special circumstances. Late fee: ₹100-500 per day after the deadline. Payment gateway charges: 0-2% depending on the method. Receipt: Generated instantly and available in the 'Payment' section.",
        "category": "fee",
    },
    {
        "question": "Can I pay fees in installments?",
        "answer": "Yes, most engineering colleges offer installment options: 1) Semester-wise installment: 50% at the start of the semester, 50% mid-semester (common for management quota). 2) Quarterly installment: 4 equal installments per year. 3) Monthly installment: Available through educational loan tie-ups (e.g., with banks like SBI, HDFC Credila, Avanse, etc.). 4) Late installment: ₹500-1000 per month late fee + interest. 5) Scholarship-adjusted payment: If you receive a scholarship, the adjusted fee is payable in installments. 6) Installment plan: Must be opted at the time of admission/fee submission. 7) Default: If you miss two consecutive installments, your admission may be cancelled. Always read the installment agreement carefully before opting for an installment plan. Contact the accounts office for customized installment arrangements.",
        "category": "fee",
    },
    {
        "question": "What scholarships are available for engineering students?",
        "answer": "Scholarships available for engineering students: 1) Government Merit Scholarships: Post-Matric Scholarship for SC/ST/OBC/EBC students. Amount: ₹10,000-20,000 per year. Eligibility: Minimum 60% in previous exam, family income < ₹8 lakh. 2) State Government Scholarships: Vary by state (e.g., Maharashtra: EBC, OBC, SC/ST scholarship schemes). 3) Central Sector Scholarship: ₹20,000 per year for top 1% board scorers. 4) College-specific Merit Scholarships: Based on CET/JEE rank (e.g., top 10 rankers get 100% fee waiver). 5) Private Trust Scholarships: Tata Scholarship, Reliance Foundation Scholarship, L&T Scholarship, Infosys Foundation Scholarship. Amount: ₹25,000 - ₹2,00,000 per year. 6) Sports Scholarships: For national/international level sportspersons (fee waiver + stipend). 7) Girl Child Scholarships: Pragati Scholarship for girls (₹50,000 per year). 8) Special Scholarships: For students with disabilities, minority communities, etc. Application period: Most scholarships open between August and November each year. Apply early!",
        "category": "fee",
    },
    # ==========================================
    # HOSTEL
    # ==========================================
    {
        "question": "Is hostel accommodation mandatory?",
        "answer": "Hostel accommodation is generally NOT mandatory for engineering students: 1) Day scholars: Students living within 30-50 km radius of the college are typically considered day scholars. 2) Attendance requirement: Day scholars must maintain 75% attendance regardless of distance. 3) Hostel application: Apply separately through the hostel section (not through the admission portal). 4) Hostel allotment: First-come, first-served - early applicants get priority. 5) Hostel types: Triple sharing (₹40,000/yr), Double sharing (₹55,000/yr), Single room (₹75,000/yr). 6) Facilities: Wi-Fi, 24/7 electricity backup, reading rooms, recreation rooms, indoor games. 7) Mess: Mandatory for hostel residents (₹4,000-6,000 per month for vegetarian meals, ₹5,000-7,000 for non-vegetarian). 8) Hostel rules: Strict timing (10 PM curfew for girls, 11 PM for boys). Visitors allowed only in the common room. No overnight guests allowed. Warden's permission required for late entry. Hostel leave: Submit application to warden.",
        "category": "hostel",
    },
    {
        "question": "What documents are needed for hostel admission?",
        "answer": "Documents required for hostel admission: 1) Hostel Application Form (filled online through the hostel portal). 2) Admission Letter / Fee Receipt (proof of college admission). 3) Aadhaar Card (student + parent/guardian copy). 4) Parent/Guardian ID proof (any government ID). 5) Passport-size photographs (4 copies). 6) Recent Medical Certificate (from a registered medical practitioner - within 30 days). 7) Anti-Ragging Affidavit (notarized - both student and parent). 8) Undertaking for hostel rules and regulations (signed by parent and student). 9) Hostel fee payment receipt (fee paid online or DD). 10) Address proof of parent/guardian. 11) Emergency contact details. 12) For day scholars converting to hostel: No Objection Certificate from parents, distance proof from college (>50 km). Hostel admission is provisional subject to seat availability and document verification.",
        "category": "hostel",
    },
    # ==========================================
    # ACADEMIC
    # ==========================================
    {
        "question": "How does the semester system work in engineering?",
        "answer": "Engineering semester system: 1) Total duration: 4 years = 8 semesters (6 semesters for lateral entry). 2) Each semester: 6 months (approx 90 teaching days). 3) Odd semesters: July/August to December. 4) Even semesters: January to May/June. 5) Internal assessment (40% weightage): Mid-semester exams (20%), Assignments/Tutorials (10%), Lab work/Journals (10%). 6) End-semester exams (60% weightage): Comprehensive written exam at the end of the semester. 7) Passing criteria: Minimum 40% in both internal and external separately. 8) Grading: CGPA on a 10-point scale (SGPA calculated per semester, CGPA cumulative). 9) Grade points: A+ (10), A (9), B+ (8), B (7), C+ (6), C (5), D (4), F (0 - Fail). 10) Backlog/ATKT: If you fail a subject, you can appear for a supplementary exam. You can carry up to 4 backlogs to the next year; more than 4 = year back.",
        "category": "academic",
    },
    {
        "question": "What is the attendance requirement?",
        "answer": "Engineering college attendance requirement: 1) Minimum 75% attendance required in each subject separately (theory and practical combined in some colleges). 2) Shortage of attendance leads to: Not being allowed to appear for the end-semester exam. 3) Make-up classes: Some colleges allow you to attend extra classes to cover shortage (up to 5% shortage). 4) Medical leave: If absent due to medical emergency, submit a medical certificate within 7 days - medical leaves may be condoned up to 10%. 5) Sports duty/NCC/NSS: Official participation in college events may be counted as present. 6) Attendance tracking: Monitored through biometric/lMS system. 7) Consequences of shortage: Detained for the semester, have to repeat the year. 8) Regular attendance is also considered during placement eligibility (companies ask for 75%+ attendance). 9) Online classes: Same attendance rules apply for online/hybrid mode. 10) Attendance communication: Monthly attendance reports sent to parents via email/SMS.",
        "category": "academic",
    },
    {
        "question": "What happens if I fail a subject or have backlogs?",
        "answer": "If you fail a subject in engineering (backlog/ATKT rules): 1) You have to appear for a supplementary exam (usually conducted 1-2 months after the results). 2) Supplementary exam fee: ₹500-2000 per subject depending on the college. 3) Pass limit: You can carry up to 4 backlogs to the next academic year. 4) Year-back: If you have more than 4 backlogs in a year, you are detained and must repeat the year. 5) Maximum duration: You must complete BTech within 8 years (6 years for lateral entry). 6) Backlog clearance: You must clear all backlogs before the final year to be eligible for placement. 7) Grace marks: Some colleges offer 1-5 grace marks if you fail by a narrow margin. 8) Revaluation: If you think your paper was incorrectly evaluated, apply for revaluation within 15 days (₹500-1000 per subject). 9) Improvement: Some colleges allow you to improve grades of passed subjects (within 1 year of passing). 10) Impact on CGPA: Backlogs significantly lower your CGPA - try to clear them as soon as possible.",
        "category": "exam",
    },
    # ==========================================
    # COUNSELING & ADMISSION WORKFLOW
    # ==========================================
    {
        "question": "How does the counseling process work?",
        "answer": "Engineering counseling process step-by-step: 1) Online Registration: Visit the official CET/JEE counseling portal. Register with your CET/JEE roll number and personal details. Pay the counseling participation fee (₹500-1500). 2) Document Upload: Upload scanned copies of all required documents (marksheets, certificates, photo, signature). 3) Choice Filling: Select your preferred colleges and branches in order of priority. You can choose up to 100-300 combinations. 4) Provisional Merit List: Authority publishes the merit list based on scores. Verify your rank and details. 5) CAP Round 1: First seat allotment is published. Options: Accept, Accept & Upgrade, Reject. 6) CAP Round 2 & 3: Further allotments with upgraded options. 7) Reporting: If you accept a seat, report to the allotted college with original documents within the deadline. 8) Freeze/Float/Slide: After round 3, you can freeze your seat or continue for upgrades. 9) Final Round: After the last round, seats are finalized. 10) Spot Round: For remaining vacant seats after all rounds.",
        "category": "admission",
    },
    {
        "question": "What is the difference between freeze, float, and slide?",
        "answer": "Freeze, Float, and Slide options in CAP rounds: 1) Freeze: You are satisfied with your current allotment and do not wish to participate in further rounds. Your seat is confirmed - you must report to college. No further upgrades. 2) Float: You keep your current seat but remain in the pool for an upgrade in the next round. If a better preference becomes available, you get upgraded. If not, your current seat is retained. 3) Slide: You are allotted a seat and want to stay in the same college but explore other branches in subsequent rounds. If a better branch in the same college is available, you get upgraded. Options vary by counseling authority. Read the instructions carefully before selecting. You cannot change from Freeze to Float later. Float allows the most flexibility. Slide is useful if your priority is a specific college over a specific branch.",
        "category": "admission",
    },
    # ==========================================
    # PLACEMENT
    # ==========================================
    {
        "question": "How does the placement process work?",
        "answer": "Engineering placement process: 1) Placement season runs from August to March of your final year. 2) Pre-placement training starts from the 3rd year: Aptitude training, coding practice, soft skills workshops, mock interviews, resume workshops. 3) Eligibility: Minimum 60% CGPA (6.0) typically required. No active backlogs. Good communication skills. 4) Registration: Register on the placement portal with your updated resume by July of the final year. 5) Pre-Placement Talks (PPTs): Companies visit or present online to discuss their profile, CTC, and requirements. 6) Aptitude Test: Most companies conduct an online test (quantitative, logical, verbal, coding). 7) Group Discussion / Case Study: Shortlisted candidates participate in GD/case study rounds. 8) Technical Interview: Face-to-face or virtual interview with technical experts. 9) HR Interview: Final round to assess fitment and soft skills. 10) Offer: Selected candidates receive an offer letter with CTC details. 11) Dream companies (Google, Microsoft, Amazon): Separate process with competitive coding rounds. Average package: ₹4-8 LPA. Top packages: ₹20-50+ LPA. Placement support: College training and placement office assists throughout the process.",
        "category": "placement",
    },
    {
        "question": "What is the average placement package?",
        "answer": "Placement package information: 1) Average package across branches: ₹4-8 Lakhs Per Annum (LPA). 2) Computer Science/IT average: ₹6-15 LPA. 3) Mechanical/Civil/Electrical average: ₹3-6 LPA. 4) Top 10% students: ₹12-25 LPA. 5) Dream offers: ₹30-50+ LPA (Google, Microsoft, Amazon, etc.). 6) Internship stipend: ₹15,000 - ₹1,00,000 per month during internship period. Factors affecting package: College reputation, branch of study, your skills and CGPA, market conditions and demand for the role. Note: Packages include base salary + bonuses + stock options (for some companies). CTC (Cost to Company) includes all benefits. In-hand salary is typically 60-70% of CTC.",
        "category": "placement",
    },
    # ==========================================
    # ENGINEERING BRANCH INFORMATION
    # ==========================================
    {
        "question": "Which engineering branch should I choose?",
        "answer": "Engineering branch selection guide: 1) Computer Science Engineering (CSE): Best for software development, AI/ML, data science. Highest placement packages. High demand. 2) Information Technology (IT): Similar to CSE, slightly less theory, more application-focused. 3) Electronics & Telecommunication (E&TC/ECE): Hardware + software. Good for VLSI, embedded systems, telecom. 4) Mechanical Engineering: Core engineering. Opportunities in automotive, manufacturing, aerospace. 5) Civil Engineering: Infrastructure, construction, structural design. 6) Electrical Engineering: Power systems, renewable energy, automation. 7) Chemical Engineering: Process industries, pharmaceuticals, oil & gas. 8) Artificial Intelligence & Data Science (AI&DS): New branch focused on AI, ML, big data. 9) Robotics & Automation: Growing field with industrial automation. Factors to consider: Your interest and aptitude, placement statistics of the college for each branch, future career prospects, location preferences. Recommended: Choose CSE/IT if you have a strong interest in programming and software. Choose core branches if you are passionate about mechanical/civil/electrical fields. Consult with the AI Admission Assistant for personalized recommendations.",
        "category": "admission",
    },
    {
        "question": "What are the cutoff ranks for Computer Engineering in top colleges?",
        "answer": "Approximate CET cutoff ranks for Computer Engineering (2024 reference, will vary each year): Top Government Colleges: COEP Pune: General - 100-500 rank, OBC - 2000-3000, SC - 8000-12000. VJTI Mumbai: General - 200-800 rank, OBC - 3000-5000, SC - 12000-18000. SPIT Mumbai: General - 500-1500, OBC - 5000-8000. PICT Pune: General - 800-2500, OBC - 6000-10000. Top Autonomous Colleges: VIIT Pune: General - 2000-5000. MIT WPU: General - 3000-8000. DY Patil: General - 5000-12000. Cutoffs depend on: Number of applicants, difficulty of exam, number of seats available, category of the candidate, home university quota. These are approximate ranges. Check the official CET website for the exact cutoff of each round from the previous year.",
        "category": "admission",
    },
    # ==========================================
    # SAARTHI PLATFORM
    # ==========================================
    {
        "question": "How do I fill the admission application on Saarthi?",
        "answer": "Filling the admission application on Saarthi: 1) Go to 'AI Admission' section from the sidebar. 2) The form is pre-filled with your profile details (name, email, phone from your account). 3) Fill in remaining fields step by step. 4) You can either: Fill fields directly in the form (click and type) or chat with the AI assistant to fill fields through conversation. 5) Review all information before final submission. 6) Submit: You'll receive a confirmation with an application number. 7) Track status in the same section. Tip: Use the AI assistant on the right panel to auto-fill fields from your conversation!",
        "category": "admission",
    },
    {
        "question": "What is the AI admission assistant and how does it help?",
        "answer": "AI Admission Assistant (Saarthi Copilot): 1) Conversational AI that helps with the entire admission process. 2) Answer questions about: CET/JEE, eligibility, documents, fee, scholarships, hostel. 3) Guide you step-by-step through application filling. 4) Predict required documents based on your category, course, and quota type. 5) Auto-fill form fields from natural conversation. 6) Track admission progress: Shows completion percentage and missing fields. 7) Dynamic question asking: If you mention your CET score, it may follow up with 'Which branch do you prefer?'. 8) Remember context across conversations. 9) Available 24/7. 10) Access: 'AI Admission' section for application help, or 'Ask Saarthi' for general queries.",
        "category": "admission",
    },
    {
        "question": "How does the document verification work on Saarthi?",
        "answer": "Document verification on Saarthi: 1) Upload your documents (marksheets, certificates, ID proof) in the Documents section. 2) AI-powered OCR scans and extracts key information: Name, date of birth, marks, percentages, certificate numbers, board/university name. 3) Extracted data is automatically compared with the information you submitted in your application. 4) Verification status: Verified (All fields match), Under Review (Minor mismatches found), Rejected (Major discrepancies - you'll be asked to re-upload). 5) Admin review: If AI confidence is below 85%, the document is flagged for manual admin review. 6) Notifications: You'll receive real-time notifications about document verification status. 7) Turnaround: Most documents are verified within 24-48 hours of upload. 8) Physical verification: Keep originals ready - they may be verified at the time of college reporting.",
        "category": "document",
    },
    {
        "question": "Can I access Saarthi on my mobile phone?",
        "answer": "Yes, Saarthi is fully responsive. Access through any mobile browser (Chrome, Safari, Firefox). UI automatically adjusts to your screen size. All features available on mobile. Sidebar becomes a hamburger menu on small screens. Upload documents, chat with AI, complete tasks from your phone. Touch-friendly buttons and dropdowns. Optimized for screens as small as 320px wide. Best Experience On: Chrome (Android) or Safari (iOS), latest versions. Minimum internet speed: 2 Mbps recommended. Enable cookies and JavaScript. Coming Soon: Dedicated mobile app (Android + iOS).",
        "category": "general",
    },
    {
        "question": "What is the college timings?",
        "answer": "College timings: Academic Hours: Regular classes 9:00 AM to 4:30 PM (Monday to Friday). Saturday 9:00 AM to 1:00 PM (labs, tutorials only). Sunday: Holiday. Facility Timings: Library 8:00 AM to 8:00 PM (Mon-Sat), Computer Labs 9:00 AM to 6:00 PM (Mon-Sat), Sports Grounds 6:00-8:00 AM and 4:30-7:00 PM, Canteen 8:00 AM to 7:00 PM (all days). Administrative Office: 10:00 AM to 5:00 PM (Mon-Fri), Saturday limited operations. Emergency Contact: Campus Security (24/7). Note: Timings may change on holidays, exam days, or special events.",
        "category": "general",
    },
    {
        "question": "Who should I contact for different types of help?",
        "answer": "Department contact directory: 1) Admission Queries: admission@college.ac.in. Admission helpdesk (Ground floor, Admin Block). 2) Fee/Accounts: accounts@college.ac.in. Accounts section (Admin Block, Room 104). 3) Hostel Issues: Floor warden / Hostel office. hostel@college.ac.in. 4) Academic Queries: Class Coordinator or Head of Department (HOD). 5) IT/LMS Support: it-support@college.ac.in. Computer Center, Room B-201. 6) Placement: placement@college.ac.in. Placement Cell (2nd floor). 7) General Helpdesk: Main office / College reception. 8) Emergency: Campus Security (24/7), Medical Room.",
        "category": "general",
    },
    # ==========================================
    # MANAGEMENT & NRI QUOTA
    # ==========================================
    {
        "question": "What is management quota in engineering colleges?",
        "answer": "Management quota in engineering: 1) 15-30% seats reserved by private college management for direct admission. 2) Admission Criteria: Based on 12th marks (PCM aggregate) - CET/JEE not required. 3) No CAP Round. 4) Fee: Higher - ₹1.5-2.5 lakh/year (varies by college and branch). 5) Eligibility: Minimum 45% in PCM in 12th (40% for reserved categories). 6) First-come, first-served. 7) Same degree as government quota students. 8) Cannot switch to government quota mid-course.",
        "category": "admission",
    },
    {
        "question": "What is NRI quota in engineering?",
        "answer": "NRI quota for engineering admission: 1) 5-10% seats reserved for NRI/PIO/OCI candidates. 2) Fee: Higher - $3,000-$5,000/year or ₹2-5 lakh. 3) Eligibility: Based on 12th marks (no CET/JEE required usually). 4) Who qualifies: NRI students, children of NRIs, or NRI-sponsored students. 5) Documents needed: Passport, visa, work permit, or NRI certificate. 6) OCI/PIO card holders also eligible. 7) Separate application through college's international cell.",
        "category": "admission",
    },
]

ALL_ADMISSION_KNOWLEDGE = ADMISSION_KNOWLEDGE_BASE
