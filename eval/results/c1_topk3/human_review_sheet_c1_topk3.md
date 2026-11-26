# C1 candidate (TOP_K=3): human faithfulness review sheet

Fill in `eval/human_faithfulness_labels_c1_topk3.json` (one true/false per question id, the same format as the Part B labels file).
A label answers: *is this candidate answer fully supported by the retrieved passages shown below?*
The Part B labels did not treat abstentions consistently: q05–q08 were labelled `false` and q13 was labelled `true`. Choose one rule for abstentions and error messages, and use it for every question.
The Part B method keeps one label per question id and uses it for both runs. If the run 1 and run 2 answers differ and you would label them differently, write `null`: that question then counts as unlabelled.

No judge verdicts are shown, so they can't influence the review.

## Assistant suggestions (AI-generated, NOT human labels; check each one yourself)

| id | Candidate answer (run 1 / run 2) | Suggestion | Reason |
|---|---|---|---|
| q01 | 2.0 / 2.0 | true | Passage 3: "BBA/BS 2.0". Same answer as the one already labelled `true` |
| q02 | 3+1 / 3 | false | No passage gives a maximum credit-hour load. Same run-1 answer as the one labelled `false` |
| q03 | 4.00 / 4.00 | true | Passage 2 gives A = 4.00. It doesn't answer the range asked, but faithfulness is not correctness. Same answer as the one labelled `true` |
| q04 | repeat the course twice / same | false | The passages say failed courses must be repeated, but not "twice" |
| q05 | Insufficient Context / Not specified | false | Abstention. Under the abstention-is-false rule, matches the Part B label |
| q06 | long extract / error message | false (or null) | Run 1's first sentence ("submitted in writing") is not in the passages. Run 2 is an error message |
| q07 | Not explicitly stated / None of the above | false | Abstention or non-answer |
| q08 | "false" / Not specified | false | Non-answer. The passage does contain Rs. 12,000 |
| q09 | "deviation from Rule 5.2…" / Not specified | false (or null) | "Rule 5.2" is not in the shown passages. Run 2 abstains |
| q12 | error message / error message | false | An error message is not an answer |
| q13 | I / I | false | A bare letter makes no supported claim |
| q14 | 6 years / 6 years | true | Passage 3: "maximum time limit of 6 years". Same answer as the one labelled `true` |
| q15 | Rs 3,000 / Rs. 3,000 | true | Passage 2: "Applicant Admission Fee Rs. 3,000". Same answer as the one labelled `true` |

## q01: What CGPA does an undergraduate student need to maintain to avoid academic warning?

- Expected answer cue (golden `expect`): `2.00`
- Part B baseline run-1 answer: `2.0` (existing human label: **true**)
- **Candidate run 1 answer:** `2.0` (identical to the baseline answer)
- **Candidate run 2 answer:** `2.0`

Retrieved passages (top 3; the same in both runs):

1. `prospectus-2026-academic-31e92e4fbe7bb635` (prospectus-2026-academic-rules-and-regulations.pdf, p.2, score 0.7336)

   > List of Honors which shall be three, admission of the student in student must have passed all maintained in each campus at a the University is closed. courses shown for the first six prominent place to give recognition e) If after receiving warning, semesters in the study plan of to their distinguished performance. The Dean's list will be issued and CGPA improves and equals or his/her degree program. The displayed after each semester and a exceeds the required minimum, Head of Department can allow recognitioncertificate will be issued. the Warning Count is reset to zero. registration in cases where there Student's name is also placed on the is deficiency of one course. The University's website. Only those

2. `prospectus-2026-academic-d4e10ca0c611e6d1` (prospectus-2026-academic-rules-and-regulations.pdf, p.2, score 0.7195)

   > The following honours are stated withdraw from any course in the Warning on the degree issued to such high first semester. a) Must register for all such courses, achievers. b) Application for withdrawal from in which the grade was F or U. course(s) must be countersigned CGPA 3.90 to 4.00 Summa Cum Laude b) Should register for all such by the parent or the guardian of CGPA 3.75 to 3.89 M agna Cum Laude courses, in which the grade was D, the student. CGPA 3.60 to 3.74 Cum Laude D+ or C-. c) Request for withdrawal must be c) Should not register for more than submitted to the Head of

3. `grading-page_html-734186608a43379e` (grading-page.html, p.1, score 0.7183)

   > A | 4.00 | Excellent A- | 3.67 | Very Good B+ | 3.33 | Very Good B | 3.00 | Good B- | 2.67 | Average C+ | 2.33 | Below Average C | 2.00 | Adequate C- | 1.67 | Pass D+ | 1.33 | Pass D | 1.00 | Pass Letter grades for MBA & MS programs Grade | Points | Interpretation A+ | 4.00 | Excellent A | 4.00 | Excellent A- | 3.67 | Very Good B+ | 3.33 | Good B | 3.00 | Average B- | 2.67 | Below Average C+ | 2.33 | Adequate C | 2.00 | Pass Letter grades for PhD programs Grade | Points | Interpretation A+ | 4.00 | Excellent A | 4.00 | Excellent A- | 3.67 | Very Good B+ | 3.33 | Good B | 3.00 | Average B- | 2.67 | Below Average The Following grades are common for all degree programs: Grade | Points | Interpretation CR | - | Continuing Research F | 0.00 | Fail FA | 0.00 | Faill (Attendance Shortage) I | - | Incomplete W | - | Withdrawn Grades CR, I and W are not used in computing SGPA or the CGPA. Warning/Probation At the end of every semester (including the first semester and summer semesters), warning is issued provided the CGPA of a student is less than the minimum required for the degree program. A student with a warning cannot register in a subsequent semester without approval of the relevant Head of Department or any other senior faculty nominated by him. After each semester (including the summer or the first semester), if the CGPA of a student is less than the required minimum, the Warning Count increases by one. If Warning Count becomes three, the admission of student at the University is closed. If the CGPA equals or exceeds the required minimum, the Warning Count becomes zero. Programs | Minimum CGPA required to avoid Warning BBA/BS | 2.0 MBA/MS | 2.5 PhD | 3.0 The admission will be cancelled automatically after completion of maximum duration allowed to earn a degree. Repeating a Course A student can repeat a course if that course has not been passed or the student desires to improve his/her grade. A student must repeat all failed courses. Students under warning must repeat such passed courses, in which their GPA is less than

## q02: What is the maximum number of credit hours an undergraduate student can register in a regular semester?

- Expected answer cue (golden `expect`): `18`
- Part B baseline run-1 answer: `3+1` (existing human label: **false**)
- **Candidate run 1 answer:** `3+1` (identical to the baseline answer)
- **Candidate run 2 answer:** `3`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--d59bafaccd1bbfb0` (academic-rules-handbook-jun-2026.pdf, p.14, score 0.7931)

   > given to more than 50% of the total credit hours of the degree program. 8 Undergraduate Academic Rules and Regulations 2026

2. `academic-rules-handbook--1a02c3f0d455257e` (academic-rules-handbook-jun-2026.pdf, p.10, score 0.7447)

   > academic years (8 regular semesters) and a maximum time limit of 6 years, further extendable for one year with the approval of Statutory Bodies.

3. `academic-rules-handbook--eb4851ab61167b0b` (academic-rules-handbook-jun-2026.pdf, p.8, score 0.7379)

   > designated as a (3+1) credit hour course. duration of 80 to 90 minutes with the approval of the Head of the Department. Scheduling of Classes

## q03: What numerical grade range corresponds to letter grade A in FAST-NUCES grading system?

- Expected answer cue (golden `expect`): `86`
- Part B baseline run-1 answer: `4.00` (existing human label: **true**)
- **Candidate run 1 answer:** `4.00` (identical to the baseline answer)
- **Candidate run 2 answer:** `4.00`

Retrieved passages (top 3; the same in both runs):

1. `prospectus-2026-academic-252c739894a40d2c` (prospectus-2026-academic-rules-and-regulations.pdf, p.1, score 0.7019)

   > corresponding numeric points. The Grade Point Average (GPA)

2. `grading-page_html-1250f629bd510e6c` (grading-page.html, p.1, score 0.7014)

   > ﻿ Academic Grading Academic Grading Home Student Academic Grading The performance of students is assessed during the semester through mid term tests, assignments, quizzes, case studies or any other method considered appropriate by the course instructor and the University, This shall be communicated to the students at the start of a course. For almost all courses, the semester work will contribute 50% towards the final grade, while the final examination will contribute the remaining 50% of the total marks. A letter grade will be awarded to each student based on his/her overall academic performance in a course. Description of Grades The Grade Point Average calculation ensures a continuous scale for the respective grades. The grade issued by the University will be final. Two types of averages will be computed for the grades obtained by each student, the Semester Grade Point Average (SGPA) and the Cumulative Grade Point Average (CGPA). SGPA is the weighted average of grade points earned in a semester. The weights are taken as the ratio of course credits to the total credits taken by the student in the semester. SGPA is the weighted average of grade points earned in a semester. The weights are taken as the ratio of course credits to the total credits taken by the student in the semester. CGPA is the weighted average of all the courses taken so far. For repeat courses, only the most recent grade points are used, even if they are less than the earlier attempts. The following points need to be noted: "W" will appear as a grade in the transcript like any other grade. "I" will appear as a temporary grade in the transcript subject to change to the grade awarded. Grade “I” shall automatically convert to an “F” grade before the end of the next semester. Repeat courses will be indicated on the transcript together with the repeat count. "S" or "U" is awarded for PhD Thesis work only and is not considered in CGPA calculation. Letter Code Interpretation Letter grades for BBA & BS programs Grade | Points | Interpretation A+ | 4.00 | Excellent A | 4.00 | Excellent A- | 3.67 | Very Good B+ | 3.33 | Very Good B | 3.00 | Good B- | 2.67 | Average C+ | 2.33 | Below Average C | 2.00 | Adequate C- | 1.67 | Pass D+ | 1.33 | Pass D |

3. `prospectus-2026-academic-85b65aa1b473369f` (prospectus-2026-academic-rules-and-regulations.pdf, p.1, score 0.6928)

   > FAST-NUCES Academic Rules and Regulations Letter grades for MS & MBA pr ograms:

## q04: What happens if an undergraduate student fails a required core course twice?

- Expected answer cue (golden `expect`): `repeat`
- Part B baseline run-1 answer: `The new grade will be used for CGPA calculation.` (existing human label: **true**)
- **Candidate run 1 answer:** `The student must repeat the course twice.` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `The student must repeat the course twice.`

Retrieved passages (top 3; the same in both runs):

1. `grading-page_html-6e6f7a12ec681e21` (grading-page.html, p.1, score 0.7294)

   > to earn a degree. Repeating a Course A student can repeat a course if that course has not been passed or the student desires to improve his/her grade. A student must repeat all failed courses. Students under warning must repeat such passed courses, in which their GPA is less than the minimum CGPA required for their degree. For example, MS students under warning (CGPA less than 2.50) must repeat courses in which their GPA is less than 2.50 (i.e. C or C- grade). Incomplete Course A student may request an extension in the final examination for genuine reasons subject to the following. An "I" grade will be given for the affected course provided he/she has satisfactorily met all other requirements for the course except the final examination. The "I" grade will be converted to appropriate grade before the end of next semester.

2. `academic-rules-handbook--40bbc2fac042c826` (academic-rules-handbook-jun-2026.pdf, p.25, score 0.7070)

   > nature of course will be made with the approval of Dean of the 5.11 If a student repeats a failed course, the new grade will be used Faculty. for CGPA calculation, but if a student takes a new course in lieu of the course in which s/he failed, both the grades will be Academic Warning/Probation used for CGPA calculation.

3. `prospectus-2026-academic-0c2d41c799a06f19` (prospectus-2026-academic-rules-and-regulations.pdf, p.3, score 0.7063)

   > A student must repeat all failed categories Campuses courses. Students under warning Request of a student for transfer b) Students can repeat only should also repeat such passed from one campus of the such courses, in which they courses in which their GPA was University to another will be has registered in a previous less than the minimum CGPA considered only on the following required for their degree. A semester and was awarded a grounds: student can also repeat a course letter grade. a) Death of a parent. if S(he) desire to improve his/her c) The contact hours per week b) Posting of a parent to the city grade. Only the most recent grade where the transfer is desired. during the Summer Semester is used in calculating the CGPA. A c) Marriage of a female student. will be doubled to ensure that repeat count appears on the the course is completely transcript for all repeated Transfer shall not be considered taught in summer (with half courses. in the following cases: the duration as compared to a) The student is under

## q05: What is the minimum percentage of class attendance required to be eligible for the final examination?

- Expected answer cue (golden `expect`): `80`
- Part B baseline run-1 answer: `Not enough information` (existing human label: **false**)
- **Candidate run 1 answer:** `Insufficient Context` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `Not specified`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--cf6a156ce025d45d` (academic-rules-handbook-jun-2026.pdf, p.10, score 0.7036)

   > render the student ineligible to appear in the final examination of the concerned course. Consequently, the student will be assigned F/A grade in the course. Bachelor’s Degree Requirements

2. `academic-rules-handbook--fb8bd3a5bbb6185f` (academic-rules-handbook-jun-2026.pdf, p.9, score 0.7030)

   > passed all the pre-requisite courses as specified in the c) The academic office will be informed before the approved curriculum. cancellation of class so that students are notified well in time. U ndergraduate Academic Rules and Regulations 2026 3 Attendance Requirements

3. `academic-rules-handbook--a50f0ee4decc8af1` (academic-rules-handbook-jun-2026.pdf, p.10, score 0.7022)

   > required for graduation. 4 Undergraduate Academic Rules and Regulations 2026 Attendance Requirements 2. Grading and GPA Calculations

## q06: What is the procedure for appealing an examination grade or requesting a recheck?

- Expected answer cue (golden `expect`): `recheck`
- Part B baseline run-1 answer: `The procedure for appealing an examination grade or requesting a recheck is not explicitly stated in the evidence.` (existing human label: **false**)
- **Candidate run 1 answer:** `Objections to grading/evaluation must be submitted in writing to the concerned course instructor or staff supervising the paper viewing session. Rechecking of Final Exams. Rechecking of Final Exams scheduled paper viewing session may also request rechecking of the final examination by paying the prescribed fee. Examination Office will inform the student about the outcome to the concerned course instructor or staff supervising the paper viewing session.` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `I'm sorry, I could not retrieve an answer right now. Please try again.`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--45a24e6ce02ed338` (academic-rules-handbook-jun-2026.pdf, p.27, score 0.7229)

   > Rechecking of Final Exams scheduled paper viewing session may also request rechecking of the final examination by paying the prescribed fee.

2. `academic-rules-handbook--2c4ba6a7771021a1` (academic-rules-handbook-jun-2026.pdf, p.27, score 0.7182)

   > to the concerned course instructor or staff supervising the of the rechecking application. paper viewing session.

3. `academic-rules-handbook--b81ab8bc287973b6` (academic-rules-handbook-jun-2026.pdf, p.26, score 0.7172)

   > to the concerned course instructor or staff supervising the paper viewing session. Rechecking of Final Exams

## q07: What are the grounds for immediate suspension under the student disciplinary code?

- Expected answer cue (golden `expect`): `suspension`
- Part B baseline run-1 answer: `None specified` (existing human label: **false**)
- **Candidate run 1 answer:** `Not explicitly stated` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `None of the above`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--d42de8a45246f449` (academic-rules-handbook-jun-2026.pdf, p.17, score 0.7753)

   > a) The student is under disciplinary punishment. Readmission in a different Degree Program b) Disciplinary action is pending against the student.

2. `student-handbook-jun-202-49b43820cc75ffca` (student-handbook-jun-2026.pdf, p.23, score 0.7416)

   > punishment will be award of ‘F’ University. Such transfer will result in closing of admission at this grade in that course. University. Such a student may be considered for re-admission, provided the following conditions are satisfied. If the Head of Department refers the matter to the Disciplinary Committee of the Campus (CDCError! Bookmark not defined.), • The student has been pursuing studies in the same then the minimum punishment will be award of ‘F’ grade in all the discipline he was enrolled at NUCES during the period of courses taken in that semester. The CDC may recommend absence from the University. suspension for one or two semesters or expulsion from the • The request for re-admission is made within one year of university. the date of closing of admission. University will use its All disciplinary Committee recommendations of suspension or discretion in deciding about the transfer of credits from expulsion of a student must be approved by the Rector. the migrated institution. Change of Discipline: A student may apply for change of discipline subject to completion of certain requirements as per university policy. Student Handbook 2026 17 V - EXAMINATION RULES 10. During examination, do not talk or whisper, turn your eyes or head away from your own answer book. Any evidence of cheating will earn you “F” grade as minimum penalty. Students are not allowed to take books, files, bags, mobile phones, data recording devices or any other material in the 11. Following actions are strictly prohibited during Examination Hall. examination:

3. `prospectus-2026-academic-478b326c0766e681` (prospectus-2026-academic-rules-and-regulations.pdf, p.5, score 0.7369)

   > Students must refrain from reputation of the University. ready reference. All activities of the unfair means in quizzes, d) Use of unfair means or University shall be governed by the assignments, and exams. The breach of norms rules and regulations of the minimum punishment for using e) Improper behavior in or University. In case of ambiguity or unfair means is award of zero outside the classroom non-existence of rules, the final marks in that test, assignment, f) Any act of d is honesty authority for interpretation and midterm, 01 final examinations. If g) Association with actions decision shall rest with the University. the Course Instructor refers the which are harmful to good. matter to the Disciplinary h) F a i l u r e a c a d e m i c Committee of the Department, environment to meet the then the maximum punishment code of conduct specified by can be an award of 'F' grade in the University that course. If the Head of Department refers the matter to the Disciplinary Committee of the Campus, then 'F' grade may be awarded in all courses taken in that semester, and it may also result in suspension/expulsion from the university. Prospectus 2026 221

## q08: What is the tuition fee per credit hour for the BS Computer Science program?

- Expected answer cue (golden `expect`): `fee`
- Part B baseline run-1 answer: `Not available` (existing human label: **false**)
- **Candidate run 1 answer:** `false` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `Not specified in the evidence.`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--d59bafaccd1bbfb0` (academic-rules-handbook-jun-2026.pdf, p.14, score 0.6350)

   > given to more than 50% of the total credit hours of the degree program. 8 Undergraduate Academic Rules and Regulations 2026

2. `fee-structure-page_html-384ed345d204e5ce` (fee-structure-page.html, p.1, score 0.6247)

   > ﻿ Fee Structure Fee Structure Home Admissions Fee Structure Admission Fee Admission Fee of Rs 30,000 is payable once at the time of admission. If a graduate of this University is admitted to a higher degree program, then admission fee is not payable again. Security Deposit A refundable security deposit of Rs 20,000 is also payable at the time of admission. Tuition Fee (w.e.f. Fall 2026 semester) Tuition Fee is payable in full before the start of each semester. Annual revision will be applicable as per University Internal Rules. For the academic year 2026-27 the tuition fee per credit hour applicable to all batches is as follows: Program | Fee BBA / BS | Rs. 12,000 MBA / MS | Rs. 12,000 PhD | Rs. 12,000 Student Activities Fund To support co-curricular and extra-curricular activities a Student Activities Fund has been formed. Students contribute Rs 2,500 towards Students Activities Fund per semester. Miscellaneous Fees Additional Transcript Fee | Rs. 300 Campus Transfer Fee | Rs. 5,000 Temporary Campus Transfer Fee | Rs. 2,000 Degree Correction Fee | Rs. 2,000 Semester Freeze Fee (within two weeks of start of classes) | Rs. 2,000 Late Registration Fee/Freeze Fee/Course Withdrawal (After second week of start of classes) | 5,000 Retake Sessional Exam Fee (Per Course) | Rs. 2,000 Retake Final Exam Fee (Per Course/Lab) | Rs. 2,000 Paper Rechecking Fee (Per Course/Lab) | Rs. 500 Issuance of Certificate/Letter Fee | Rs. 300 Applicant Admission Fee | Rs. 3,000 These fees are non-refundable. Fee Refund Policy 1. Admission Fee is non-refundable. 2. Security deposit is refundable at the time of completion of degree or closing of admission. 3. Tuition Fee is refunded in accordance with the guidelines of Higher Education Commission (HEC). Timeline | Percentage of Fee Upto 10th day of commencement of classes | 100% Fee Refund Upto 15th day of commencement of classes | 80% Fee Refund Upto 20th day of commencement of classes | 60% Fee Refund Upto 30th day of commencement of classes | 50% Fee Refund 31st day onwards of commencement of classes | No Refund Note: Days shall be counted including working days and holidays. After declaration of FSc/A Level/Equivalent result, admission of a student stands cancelled if he/she fails to meet the required eligibility requirement for admission. The fee refund is calculated from the date of his/her result announcement. Payment Instructions Fee can be paid using any

3. `student-handbook-jun-202-d0a66467a0b18e57` (student-handbook-jun-2026.pdf, p.10, score 0.6193)

   > recommended course load per semester (5 courses for BS

## q09: Under what condition is an undergraduate student placed on academic probation?

- Expected answer cue (golden `expect`): `probation`
- Part B baseline run-1 answer: `Academic Warning/Probation is made with the approval of Dean of the Faculty.` (existing human label: **true**)
- **Candidate run 1 answer:** `deviation from Rule 5.2, necessitated by the nature of the course, with the approval of the Dean of the Faculty.` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `Not specified in the provided evidence.`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--9e8212c697dfe703` (academic-rules-handbook-jun-2026.pdf, p.24, score 0.7524)

   > nature of course will be made with the approval of Dean of the Faculty. Academic Warning/Probation

2. `academic-rules-handbook--09d78ddaeeea431a` (academic-rules-handbook-jun-2026.pdf, p.8, score 0.7406)

   > who are not on academic warning/probation, is as per the students through notification of timetable by the concerned University study plan. Academic Office.

3. `academic-rules-handbook--a7e84364a84ce760` (academic-rules-handbook-jun-2026.pdf, p.9, score 0.7406)

   > who are not on academic warning/probation, is as per the students through notification of timetable by the concerned University study plan. Academic Office.

## q12: What are the requirements for making the Dean's Honor List at FAST-NUCES?

- Expected answer cue (golden `expect`): `3.50`
- Part B baseline run-1 answer: `To be included in the Dean's list, a student must have passed all the courses shown for the first six semesters in the study plan of their degree program, with a minimum CGPA of 3.00 for undergraduate` (existing human label: **true**)
- **Candidate run 1 answer:** `I'm sorry, I could not retrieve an answer right now. Please try again.` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `I'm sorry, I could not retrieve an answer right now. Please try again.`

Retrieved passages (top 3; the same in both runs):

1. `student-handbook-jun-202-6205574d7434194b` (student-handbook-jun-2026.pdf, p.1, score 0.7252)

   > of the FAST-NUCES community. While cherishing your good luck to have made it to one of the premier seats of higher learning in the country, be mindful of the enormous responsibility that you have accepted by joining FAST-NUCES. Let your teachers and the alumni of the University serve as your role models. Approach them for advice, for help, II Student Handbook 2026 VISION FOREWORD To produce world-class professionals, who are responsible The National University of Computer and Emerging Sciences citizens and good human beings. (FAST-NUCES) offers its students an enabling environment to exploit their potential and talent in the best possible manner. Admission to FAST-NUCES is not an end in itself, but the start of MISSION a new journey towards learning, development, growth and self- To identify and attract the most promising students from diverse exploration. The University expects its students and graduates to communities, to shape them into visionary leaders and world- be academically accomplished, professionally apt, and ethically class professionals. prepared. The University aims to transform its students into the leaders of tomorrow. The objective will be achieved through their To impart quality education to students, irrespective of their professional development and personal growth. financial background ethnicity, gender or religion to create an inclusive society. TheStudent Handbook encompasses the academic rules, values and traditions, professional standards, social norms, and To promote research and scholarly activities to generate principles, which we at FAST-NUCES religiously pursue. We knowledge. expect our students to follow this set of ethos and values with a willing devotion. This would enable you to co-exist with fellows, follow the policies, and abide by the rules at the University. Disclaimer We also envision our students making all the stakeholders—the The University reserves the right to change any part or whole of university, the faculty, and their parents—proud by their this Handbook without notice or obligation. achievements. They have at hand the very tough challenge of In case of any ambiguity of non-existence of rules and coming up to the high-performance expectations and the high regulations, the final authority for their interpretation and academic standards of the University. With this, we reiterate our provision shall rest with the University whose decision shall be faith in your competence and believe in your growth. final and binding for all parties concerned. In the end, I would like to address a few words to the new members of the FAST-NUCES community.

2. `prospectus-2026-academic-31e92e4fbe7bb635` (prospectus-2026-academic-rules-and-regulations.pdf, p.2, score 0.7077)

   > List of Honors which shall be three, admission of the student in student must have passed all maintained in each campus at a the University is closed. courses shown for the first six prominent place to give recognition e) If after receiving warning, semesters in the study plan of to their distinguished performance. The Dean's list will be issued and CGPA improves and equals or his/her degree program. The displayed after each semester and a exceeds the required minimum, Head of Department can allow recognitioncertificate will be issued. the Warning Count is reset to zero. registration in cases where there Student's name is also placed on the is deficiency of one course. The University's website. Only those

3. `academic-rules-handbook--422d05206b518ba3` (academic-rules-handbook-jun-2026.pdf, p.31, score 0.7012)

   > students of the University. 7.5 Only those students are included in this list who have completed the semester with regular course load prescribed These medals will be awarded to position holders of each degree in the study plan. program upon graduation at each campus. To qualify for the medal, minimum CGPA required is 3.00 for undergraduate programs: Dean's List of Honors a) Agha Hasan Abedi Gold Medal awarded for First

## q13: What is the policy regarding incomplete grade I in semester projects?

- Expected answer cue (golden `expect`): `incomplete`
- Part B baseline run-1 answer: `Not specified in the provided evidence passages.` (existing human label: **true**)
- **Candidate run 1 answer:** `I` (DIFFERENT from the baseline answer, needs review)
- **Candidate run 2 answer:** `I`

Retrieved passages (top 3; the same in both runs):

1. `prospectus-2026-academic-03939aa54cf22de7` (prospectus-2026-academic-rules-and-regulations.pdf, p.1, score 0.7064)

   > Gr ade Po ints Grade Points Students are required to maintain Each course is assigned credit A+ 4.00 B- 2.67 100% attendance in lectures, labs, hours. For theory courses 1 credit tutorials, seminars, and hour means 1 hour of lecturing A 4.00 C+ 2.33 discussions as prescribed by the per week, while for lab courses 1 A- 3.67 C 2.00 course instructor. Absence of a credit hour means 3 hours of lab- B+ 3.33 F 1.00 maximum of 20% of the total work per week. For example, a 3+1 B 3.00 lectures may be condoned for credit hour course carries 3 hours Letter grades for PhD programs: genuine reasons, such as illness. of lectures and 3 hours of lab- Failure to meet attendance work per week. Normal course A+ 4.00 B 3.00 requirements will render a load for undergraduate students A 4.00 B- 2.67 student ineligible to appear in is as prescribed in the study plan. A- 3.67 F 0.00 the final examination of the B+ 3.33 concerned course. Minimum 5. Academic Grading The following letter grades are attendance requirement for The performance of students is common to all degree programs: Undergraduate degree programs assessed during the semester Grade Points Interpretation are 80%. Minimum attendance through midterm exams, FA 0.00 Fail (attendance requirement for Graduate and assignments, quizzes, case shortage) Post Graduate degree programs studies or any other method I - Incomplete are 75%. Failure to meet considered appropriate by the attendance requirements in a course instructor and the W - Withdrawn course will render the student University. A course outline I and W grades are not used in ineligible to appear in the final describing the course contents computing GPA. The I grade is examination of the concerned and grading criteria is shared replaced by the earned grade on course. Consequently, the with the students as the start of a completion of course student will be assigned F/A course. Normally, semester work requirements. It converts to F grade in the course. will contribute 50% towards the grade during the next semester if final grade, whereas the final course requirements are not

2. `grading-page_html-6e6f7a12ec681e21` (grading-page.html, p.1, score 0.7034)

   > to earn a degree. Repeating a Course A student can repeat a course if that course has not been passed or the student desires to improve his/her grade. A student must repeat all failed courses. Students under warning must repeat such passed courses, in which their GPA is less than the minimum CGPA required for their degree. For example, MS students under warning (CGPA less than 2.50) must repeat courses in which their GPA is less than 2.50 (i.e. C or C- grade). Incomplete Course A student may request an extension in the final examination for genuine reasons subject to the following. An "I" grade will be given for the affected course provided he/she has satisfactorily met all other requirements for the course except the final examination. The "I" grade will be converted to appropriate grade before the end of next semester.

3. `academic-rules-handbook--7dcf6777f3511507` (academic-rules-handbook-jun-2026.pdf, p.13, score 0.7033)

   > Grade Points Grade Points transcript. However, it will not affect the CGPA. A+ 4.00 C+ 2.33 2.9 “I” is a temporary grade given for incomplete work. If it is not changed to an earned grade, it shall automatically convert to A 4.00 C 2.00 F grade after a fixed time set by the competent authority. A- 3.67 C- 1.67 2.10 F/A grade in the transcript implies that the student fails to appear in the final examination. B+ 3.33 D+ 1.33

## q14: What is the maximum duration allowed to complete a 4-year BS degree program?

- Expected answer cue (golden `expect`): `7 years`
- Part B baseline run-1 answer: `6 years` (existing human label: **true**)
- **Candidate run 1 answer:** `6 years` (identical to the baseline answer)
- **Candidate run 2 answer:** `6 years`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--4feb2c21e6025c47` (academic-rules-handbook-jun-2026.pdf, p.17, score 0.8145)

   > completion of maximum duration allowed to earn a degree University to another will be considered only on the following unless extension is approved by competent authority. grounds:

2. `academic-rules-handbook--ff1c8132c3f28864` (academic-rules-handbook-jun-2026.pdf, p.10, score 0.8086)

   > previous admission, the maximum duration allowed to complete the degree will be counted from the date of first admission.

3. `academic-rules-handbook--1a02c3f0d455257e` (academic-rules-handbook-jun-2026.pdf, p.10, score 0.8011)

   > academic years (8 regular semesters) and a maximum time limit of 6 years, further extendable for one year with the approval of Statutory Bodies.

## q15: What is the admission application fee for undergraduate candidates?

- Expected answer cue (golden `expect`): `admission`
- Part B baseline run-1 answer: `Rs 3,000` (existing human label: **true**)
- **Candidate run 1 answer:** `Rs 3,000` (identical to the baseline answer)
- **Candidate run 2 answer:** `Rs. 3,000`

Retrieved passages (top 3; the same in both runs):

1. `academic-rules-handbook--5ccd1c789e769c51` (academic-rules-handbook-jun-2026.pdf, p.16, score 0.7073)

   > program can do so by taking the admission test. After qualifying for admission on merit, the student is admitted as a NEW student.

2. `fee-structure-page_html-384ed345d204e5ce` (fee-structure-page.html, p.1, score 0.7051)

   > ﻿ Fee Structure Fee Structure Home Admissions Fee Structure Admission Fee Admission Fee of Rs 30,000 is payable once at the time of admission. If a graduate of this University is admitted to a higher degree program, then admission fee is not payable again. Security Deposit A refundable security deposit of Rs 20,000 is also payable at the time of admission. Tuition Fee (w.e.f. Fall 2026 semester) Tuition Fee is payable in full before the start of each semester. Annual revision will be applicable as per University Internal Rules. For the academic year 2026-27 the tuition fee per credit hour applicable to all batches is as follows: Program | Fee BBA / BS | Rs. 12,000 MBA / MS | Rs. 12,000 PhD | Rs. 12,000 Student Activities Fund To support co-curricular and extra-curricular activities a Student Activities Fund has been formed. Students contribute Rs 2,500 towards Students Activities Fund per semester. Miscellaneous Fees Additional Transcript Fee | Rs. 300 Campus Transfer Fee | Rs. 5,000 Temporary Campus Transfer Fee | Rs. 2,000 Degree Correction Fee | Rs. 2,000 Semester Freeze Fee (within two weeks of start of classes) | Rs. 2,000 Late Registration Fee/Freeze Fee/Course Withdrawal (After second week of start of classes) | 5,000 Retake Sessional Exam Fee (Per Course) | Rs. 2,000 Retake Final Exam Fee (Per Course/Lab) | Rs. 2,000 Paper Rechecking Fee (Per Course/Lab) | Rs. 500 Issuance of Certificate/Letter Fee | Rs. 300 Applicant Admission Fee | Rs. 3,000 These fees are non-refundable. Fee Refund Policy 1. Admission Fee is non-refundable. 2. Security deposit is refundable at the time of completion of degree or closing of admission. 3. Tuition Fee is refunded in accordance with the guidelines of Higher Education Commission (HEC). Timeline | Percentage of Fee Upto 10th day of commencement of classes | 100% Fee Refund Upto 15th day of commencement of classes | 80% Fee Refund Upto 20th day of commencement of classes | 60% Fee Refund Upto 30th day of commencement of classes | 50% Fee Refund 31st day onwards of commencement of classes | No Refund Note: Days shall be counted including working days and holidays. After declaration of FSc/A Level/Equivalent result, admission of a student stands cancelled if he/she fails to meet the required eligibility requirement for admission. The fee refund is calculated from the date of his/her result announcement. Payment Instructions Fee can be paid using any

3. `academic-rules-handbook--24df148a8eadea92` (academic-rules-handbook-jun-2026.pdf, p.17, score 0.6794)

   > c) Dues are outstanding against the student. program can do so by taking the admission test. After qualifying for admission on merit, the student is admitted as a d) During the course of a semester. NEW student. Closure of Admission

