"""Hand-written fictional content for the demo workspace. No real person, partner, property or figure is described."""

OBJECTIVES = [
    ("SO1", "Expand economic opportunity for young people", 5),
    ("SO2", "Build sustainable property income", 4),
    ("SO3", "Strengthen community partnerships", 4),
    ("SO4", "Grow audience and program enrollment", 3),
    ("SO5", "Run a transparent, efficient organization", 3),
    ("SO6", "Identify viable clean energy investments", 2),
]

SKILLS = ["Project Management", "Program Facilitation", "Content Production", "Social Media", "Graphic Design", "Web Development", "Financial Analysis",
          "Property Analysis", "Community Outreach", "Event Coordination", "Energy Research", "Administration", "Data Analysis", "Grant Writing"]

# name, title, department, type, weekly hours, hourly cost, skills
PEOPLE = {
    "eleanor": ("Eleanor Whitfield", "Executive Director", "ADMIN", "Employee", 10, 72, {"Project Management": 5, "Financial Analysis": 4}),
    "marcus": ("Marcus Bell", "Business Analyst", "ADMIN", "Employee", 30, 48, {"Data Analysis": 5, "Financial Analysis": 4, "Project Management": 3}),
    "grace": ("Grace Okafor", "Operations Manager", "ADMIN", "Employee", 30, 50, {"Administration": 5, "Project Management": 4}),
    "daniel": ("Daniel Cho", "Administrative Coordinator", "ADMIN", "Employee", 32, 32, {"Administration": 4, "Event Coordination": 3, "Social Media": 2}),
    "priya": ("Priya Raman", "Marketing Manager", "MARKETING", "Employee", 40, 52, {"Social Media": 4, "Content Production": 3, "Project Management": 4, "Data Analysis": 3}),
    "leo": ("Leo Martins", "Content Producer", "MARKETING", "Employee", 40, 40, {"Content Production": 5, "Graphic Design": 3}),
    "hannah": ("Hannah Fischer", "Social Media Specialist", "MARKETING", "Employee", 40, 36, {"Social Media": 5, "Content Production": 3}),
    "omar": ("Omar Haddad", "Graphic Designer", "MARKETING", "Contractor", 20, 45, {"Graphic Design": 5}),
    "sofia": ("Sofia Alvarez", "Youth Program Manager", "YOUTH", "Employee", 40, 50, {"Program Facilitation": 5, "Project Management": 4}),
    "jamal": ("Jamal Turner", "Program Coordinator", "YOUTH", "Employee", 40, 36, {"Program Facilitation": 4, "Event Coordination": 4, "Community Outreach": 3}),
    "wei": ("Wei Zhang", "Venture Mentor", "YOUTH", "Contractor", 16, 48, {"Program Facilitation": 4, "Financial Analysis": 3}),
    "robert": ("Robert Kline", "Real Estate Manager", "REALESTATE", "Employee", 40, 58, {"Property Analysis": 5, "Project Management": 4, "Financial Analysis": 4}),
    "amara": ("Amara Diallo", "Real Estate Analyst", "REALESTATE", "Employee", 40, 44, {"Property Analysis": 4, "Financial Analysis": 4, "Data Analysis": 3}),
    "victor": ("Victor Petrov", "Renovation Coordinator", "REALESTATE", "Contractor", 25, 46, {"Property Analysis": 3, "Project Management": 3}),
    "lucia": ("Lucia Moretti", "Community Development Manager", "COMMUNITY", "Employee", 40, 50, {"Community Outreach": 5, "Project Management": 4, "Grant Writing": 4}),
    "noah": ("Noah Bennett", "Outreach Coordinator", "COMMUNITY", "Employee", 40, 34, {"Community Outreach": 4, "Event Coordination": 4}),
    "ingrid": ("Ingrid Solberg", "Energy Research Lead", "ENERGY", "Employee", 40, 54, {"Energy Research": 5, "Data Analysis": 4, "Grant Writing": 3}),
    "arjun": ("Arjun Mehta", "Energy Research Intern", "ENERGY", "Intern", 20, 22, {"Energy Research": 3, "Data Analysis": 3}),
    "chloe": ("Chloe Dubois", "Digital Manager", "DIGITAL", "Employee", 40, 50, {"Web Development": 4, "Project Management": 4, "Content Production": 3}),
    "samuel": ("Samuel Osei", "Web Developer", "DIGITAL", "Contractor", 24, 55, {"Web Development": 5, "Graphic Design": 2}),
}

# The team of four that runs the focus areas, and who takes over the work the full demonstration gives to someone else.
FOCUS_PEOPLE = {
    "eleanor": ("Eleanor Whitfield", "Executive Director", "YOUTH", "Employee", 30, 72, {"Project Management": 5, "Program Facilitation": 4, "Financial Analysis": 4, "Event Coordination": 3, "Community Outreach": 3}),
    "priya": ("Priya Raman", "Marketing Manager", "MARKETING", "Employee", 40, 52, {"Social Media": 4, "Content Production": 3, "Project Management": 4, "Graphic Design": 3, "Data Analysis": 3}),
    "jamal": ("Jamal Turner", "Youth Coordinator", "YOUTH", "Employee", 40, 36, {"Program Facilitation": 4, "Event Coordination": 4, "Community Outreach": 4}),
    "leo": ("Leo Martins", "Media Intern", "MARKETING", "Intern", 25, 20, {"Content Production": 4, "Social Media": 3, "Graphic Design": 3}),
}
FOCUS_STANDS_IN = {"sofia": "eleanor", "hannah": "leo", "marcus": "eleanor", "grace": "eleanor"}
FOCUS_TEAMS = {
    "Youth Entrepreneurship Program, Cohort 5": {"jamal": 14, "eleanor": 8}, "Youth Alumni Venture Fund": {"eleanor": 6, "jamal": 4}, "School Partnership Outreach": {"jamal": 10},
    "MOREtv Season 2": {"leo": 10, "priya": 8}, "Program Enrollment Campaign, Winter": {"priya": 10, "leo": 4}, "Quarterly Print Magazine": {"leo": 5, "priya": 4}, "Social Media Content Engine": {"priya": 7, "leo": 5}, "Community Podcast": {"leo": 3},
}

PM, PF, CP, SM, GD, WD, FA, PA, CO, EC, ER, AD, DA, GW = SKILLS

# Completed and closed work: name, dept, status, start week, end week (relative to the as-of date), days late, budget, spend ratio, team, objective, impact, scores
HISTORY = [
    ("Youth Entrepreneurship Program, Cohort 1", "YOUTH", "Completed", -98, -90, 0, 18500, .97, {"sofia": 16, "jamal": 14}, 1, (5, 4, 4, 4, 4, 3)),
    ("Youth Entrepreneurship Program, Cohort 2", "YOUTH", "Completed", -74, -66, 3, 19200, 1.01, {"sofia": 16, "jamal": 14, "wei": 6}, 1, (5, 4, 4, 4, 5, 3)),
    ("Youth Entrepreneurship Program, Cohort 3", "YOUTH", "Completed", -50, -42, 0, 19800, .99, {"sofia": 16, "jamal": 14, "wei": 6}, 1, (5, 4, 4, 4, 5, 3)),
    ("Youth Entrepreneurship Program, Cohort 4", "YOUTH", "Completed", -26, -18, 6, 20500, 1.03, {"sofia": 16, "jamal": 15, "wei": 6}, 1, (5, 4, 4, 3, 5, 4)),
    ("Mentor Recruitment Drive", "YOUTH", "Completed", -86, -76, 0, 4200, .81, {"jamal": 8}, 1, (4, 3, 4, 4, 4, 2)),
    ("Maple Street Rental Conversion", "REALESTATE", "Completed", -100, -70, 24, 92000, 1.07, {"robert": 14, "victor": 12}, 2, (4, 4, 4, 3, 3, 3)),
    ("Tenant Services Review", "REALESTATE", "Completed", -64, -54, 0, 6500, .88, {"amara": 10}, 2, (3, 3, 4, 4, 4, 2)),
    ("Oakview Triplex Refurbishment", "REALESTATE", "Completed", -52, -28, 16, 78000, 1.04, {"robert": 12, "victor": 12}, 2, (4, 4, 4, 3, 4, 3)),
    ("Winter Coat and Food Drive", "COMMUNITY", "Completed", -56, -49, 0, 7800, .94, {"noah": 14, "lucia": 6}, 3, (4, 4, 4, 4, 5, 5)),
    ("Neighborhood Listening Sessions", "COMMUNITY", "Completed", -82, -72, 5, 5200, .9, {"lucia": 10, "noah": 10}, 3, (4, 3, 4, 4, 4, 2)),
    ("Partner Organization Directory", "COMMUNITY", "Completed", -40, -31, 9, 3600, .86, {"noah": 10}, 3, (3, 3, 4, 4, 4, 2)),
    ("Spring Community Fair", "COMMUNITY", "Completed", -43, -34, 0, 14500, 1.05, {"lucia": 12, "noah": 14, "daniel": 5}, 3, (4, 4, 3, 3, 4, 4)),
    ("MOREtv Season 1", "MARKETING", "Completed", -92, -72, 19, 24000, 1.09, {"leo": 18, "priya": 6}, 4, (3, 4, 3, 3, 3, 2)),
    ("Brand Guidelines Refresh", "MARKETING", "Completed", -70, -61, 7, 8400, .98, {"omar": 12, "priya": 5}, 4, (3, 3, 4, 3, 4, 2)),
    ("Program Enrollment Campaign, Spring", "MARKETING", "Completed", -48, -39, 0, 9800, .95, {"hannah": 14, "leo": 8}, 4, (4, 4, 4, 3, 4, 4)),
    ("Annual Impact Film", "MARKETING", "Completed", -33, -23, 12, 12500, 1.02, {"leo": 14, "omar": 6}, 4, (3, 3, 3, 3, 4, 3)),
    ("Office Lighting Efficiency Upgrade", "ENERGY", "Completed", -60, -51, 0, 11200, .92, {"ingrid": 10}, 6, (3, 3, 4, 4, 5, 2)),
    ("Solar Incentive Policy Review", "ENERGY", "Completed", -36, -25, 4, 4800, .83, {"ingrid": 12, "arjun": 8}, 6, (4, 3, 4, 4, 4, 3)),
    ("Website Accessibility Fixes", "DIGITAL", "Completed", -62, -52, 10, 9400, 1.01, {"samuel": 12, "chloe": 6}, 5, (3, 4, 4, 4, 4, 3)),
    ("Online Donation Form", "DIGITAL", "Completed", -30, -22, 0, 5600, .9, {"samuel": 10, "chloe": 4}, 5, (4, 4, 4, 4, 4, 3)),
    ("Records Retention Policy", "ADMIN", "Completed", -78, -68, 0, 3000, .75, {"grace": 8}, 5, (3, 3, 5, 4, 4, 2)),
    ("Shared Calendar Rollout", "ADMIN", "Completed", -24, -17, 2, 2400, .8, {"daniel": 8, "grace": 4}, 5, (3, 3, 5, 4, 5, 2)),
    ("Pop-up Merchandise Store", "MARKETING", "Cancelled", -45, -30, 0, 9000, .28, {"priya": 6}, 4, (2, 2, 2, 2, 3, 1)),
    ("Small Wind Turbine Pilot", "ENERGY", "Cancelled", -54, -30, 0, 26000, .11, {"ingrid": 8}, 6, (2, 2, 1, 2, 1, 1)),
    ("Volunteer Handbook, First Edition", "COMMUNITY", "Archived", -97, -88, 0, 1800, .9, {"noah": 6}, 3, (3, 2, 5, 4, 5, 1)),
]

# Open work: name, dept, status, start, target, budget, spent ratio, progress, days since update, team, objective, skills, scores, extras
OPEN = [
    ("Youth Entrepreneurship Program, Cohort 5", "YOUTH", "Active", -4, 3, 21000, .58, .56, 2, {"sofia": 18, "jamal": 18, "wei": 8}, 1, {PF: .75, EC: .15, PM: .1}, (5, 5, 4, 3, 5, 5), {"mandatory": True}),
    ("Youth Alumni Venture Fund", "YOUTH", "Active", -14, 12, 32000, .2, .24, 26, {"sofia": 14, "wei": 5}, 1, {PF: .6, FA: .2, PM: .2}, (5, 5, 3, 3, 3, 4), {}),
    ("School Partnership Outreach", "YOUTH", "Active", -9, 11, 6800, .37, .46, 5, {"jamal": 18, "sofia": 4}, 1, {CO: .3, PF: .7}, (4, 4, 4, 3, 4, 3), {}),
    ("Riverside Duplex Renovation", "REALESTATE", "Active", -22, 5, 145000, 1.06, .71, 3, {"robert": 14, "victor": 20}, 2, {PA: .6, PM: .4}, (4, 4, 3, 3, 4, 4), {"remaining": 17500, "revenue": True}),
    ("Harbor Court Acquisition", "REALESTATE", "Active", -7, 10, 58000, .3, .4, 4, {"robert": 12, "amara": 16}, 2, {PA: .55, FA: .45}, (4, 4, 4, 4, 3, 4), {"revenue": True}),
    ("Rental Portfolio Reporting", "REALESTATE", "Active", -12, 8, 7500, .5, .6, 6, {"amara": 12}, 2, {FA: .6, DA: .4}, (4, 3, 4, 4, 4, 2), {}),
    ("Community Garden Network", "COMMUNITY", "Active", -24, 6, 16500, .91, .68, 4, {"lucia": 12, "noah": 12}, 3, {CO: .7, EC: .3}, (4, 4, 3, 4, 4, 4), {"remaining": 1400}),
    ("Neighborhood Resource Hub", "COMMUNITY", "Active", -18, 14, 38000, .47, .52, 1, {"lucia": 16, "noah": 14}, 3, {CO: .6, PM: .2, GW: .2}, (5, 4, 3, 3, 3, 3), {}),
    ("MOREtv Season 2", "MARKETING", "Active", -10, 9, 27000, .52, .45, 3, {"leo": 26, "priya": 8, "omar": 6}, 4, {CP: .7, GD: .2, SM: .1}, (3, 4, 3, 2, 4, 3), {}),
    ("Program Enrollment Campaign, Winter", "MARKETING", "Active", -5, 6, 12500, .46, .47, 2, {"hannah": 22, "leo": 8, "priya": 11, "omar": 6}, 4, {SM: .55, CP: .3, GD: .15}, (5, 4, 4, 3, 4, 5), {}),
    ("Quarterly Print Magazine", "MARKETING", "Active", -13, 8, 14000, .55, .5, 8, {"leo": 16, "omar": 10, "priya": 6}, 4, {CP: .6, GD: .4}, (2, 2, 2, 2, 3, 2), {}),
    ("Social Media Content Engine", "MARKETING", "Active", -20, 12, 9500, .6, .62, 5, {"hannah": 20, "priya": 12}, 4, {SM: .7, CP: .3}, (3, 3, 4, 3, 4, 3), {}),
    ("Community Solar Feasibility Study", "ENERGY", "Active", -11, 9, 13500, .42, .5, 7, {"ingrid": 20, "arjun": 12}, 6, {ER: .7, DA: .3}, (4, 4, 4, 4, 3, 3), {}),
    ("Energy Audit Toolkit", "ENERGY", "Active", -16, 4, 5400, .5, .38, 19, {"arjun": 6, "ingrid": 4}, 6, {ER: 1.0}, (3, 3, 4, 4, 3, 2), {}),
    ("MORE Website Relaunch", "DIGITAL", "Active", -26, -2, 34000, .88, .72, 3, {"chloe": 14, "samuel": 16}, 5, {WD: .8, GD: .2}, (4, 4, 3, 3, 3, 4), {"remaining": 5200, "blocker": "Final page copy has not been approved"}),
    ("Online Program Registration", "DIGITAL", "Active", -6, 7, 9800, .28, .3, 6, {"samuel": 5, "chloe": 10}, 1, {WD: .9, PM: .1}, (4, 4, 4, 3, 4, 4), {"depends": ["MORE Website Relaunch"]}),
    ("Finance Process Standardization", "ADMIN", "Active", -15, 5, 4500, .55, .7, 17, {"grace": 12, "marcus": 8}, 5, {AD: .5, FA: .5}, (4, 3, 5, 4, 4, 3), {"no_metrics": True}),
    ("Volunteer Onboarding Redesign", "COMMUNITY", "Active", -8, 5, 3200, .4, .55, 9, {"noah": 8}, 3, {CO: .5, AD: .5}, (3, 3, 4, 4, 5, 3), {"no_owner": True}),
    ("Grant Reporting Calendar", "ADMIN", "Approved", 1, 9, 2200, 0, 0, 10, {"daniel": 8, "lucia": 3}, 5, {AD: .6, GW: .4}, (4, 3, 5, 4, 5, 4), {}),
    ("Tenant Energy Savings Pilot", "ENERGY", "Approved", 2, 15, 16800, 0, 0, 12, {"ingrid": 6, "amara": 5}, 6, {ER: .6, PA: .4}, (4, 4, 4, 4, 3, 3), {"depends": ["Community Solar Feasibility Study"]}),
    ("Content Governance Policy", "DIGITAL", "Approved", 3, 11, 1500, 0, 0, 14, {"chloe": 5}, 5, {WD: .3, AD: .7}, (3, 3, 5, 3, 5, 3), {}),
    ("Community Podcast", "MARKETING", "On Hold", -19, 8, 8800, .3, .2, 40, {"leo": 8}, 4, {CP: .8, SM: .2}, (3, 3, 3, 2, 3, 1), {}),
    ("Oak Street Lot Assessment", "REALESTATE", "On Hold", -17, 14, 5200, .22, .25, 33, {"amara": 6}, 2, {PA: 1.0}, (3, 3, 3, 3, 3, 2), {}),
    # Proposals: requested budget, estimated hours in extras
    ("Financial Literacy Micro-Workshops", "YOUTH", "Under Evaluation", 3, 11, 2400, 0, None, 5, {}, 1, {FA: .5, CO: .3, EC: .2}, (5, 5, 5, 4, 5, 4), {"hours": 72}),
    ("Youth Podcast Studio", "YOUTH", "Under Evaluation", 1, 11, 18500, 0, None, 7, {}, 1, {CP: .7, PF: .3}, (4, 4, 3, 2, 3, 3), {"hours": 680}),
    ("Affordable Housing Partnership", "REALESTATE", "Under Evaluation", 4, 26, 64000, 0, None, 9, {}, 2, {PA: .4, CO: .3, GW: .3}, (5, 5, 3, 3, 2, 3), {"hours": 520}),
    ("Community Impact Survey", "COMMUNITY", "Under Evaluation", 2, 10, 4200, 0, None, 3, {}, 3, {DA: .6, CO: .4}, (4, 4, 4, 4, 4, 3), {"hours": 110}),
    ("Paid Social Expansion", "MARKETING", "Under Evaluation", 1, 10, 15000, 0, None, 6, {}, 4, {SM: .8, DA: .2}, (3, 3, 3, 2, 4, 3), {"hours": 190}),
    ("EV Charging Site Research", "ENERGY", "Proposed", 5, 15, 7200, 0, None, 11, {}, 6, {ER: .8, PA: .2}, (3, 2, 3, 4, 3, 2), {"hours": 150}),
    ("Member Mobile App", "DIGITAL", "Proposed", 4, 28, 85000, 0, None, 15, {}, 5, {WD: .8, GD: .2}, (2, 3, 1, 1, 2, 2), {"hours": 1100}),
    ("Donor Relationship System", "ADMIN", "Proposed", 6, 18, 12000, 0, None, 4, {}, 5, {AD: .4, DA: .4, WD: .2}, (4, 4, 3, 3, 3, 3), {"hours": 210}),
    ("Holiday Partner Market", "COMMUNITY", "Proposed", 8, 16, 9500, 0, None, 2, {}, 3, {EC: .7, CO: .3}, None, {"hours": 160, "no_metrics": True}),
]

TASK_TITLES = {
    "YOUTH": ["Confirm venue and schedule", "Recruit participants", "Prepare workshop materials", "Brief mentors", "Run kickoff session", "Collect baseline survey", "Review team deliverables", "Hold mentor check-ins", "Plan showcase", "Collect closing survey", "Settle program costs", "Write lessons learned"],
    "REALESTATE": ["Inspect property", "Collect contractor quotes", "Update cost model", "Confirm permits", "Review title documents", "Negotiate terms", "Schedule site work", "Track change orders", "Check rent comparables", "Approve invoices", "Final walkthrough", "Prepare handover file"],
    "COMMUNITY": ["Map local partners", "Agree roles with partners", "Recruit volunteers", "Book space", "Publish event details", "Run planning meeting", "Order supplies", "Coordinate volunteers", "Record attendance", "Gather feedback", "Report to partners", "Archive contacts and notes"],
    "MARKETING": ["Write creative brief", "Build content calendar", "Draft scripts", "Film footage", "Edit first cut", "Design artwork", "Set up tracking links", "Schedule posts", "Review performance", "Adjust targeting", "Publish final assets", "Summarize results"],
    "ENERGY": ["Define research question", "Collect utility data", "Interview potential partners", "Review incentives", "Model savings", "Estimate installation cost", "Check site constraints", "Draft findings", "Peer review findings", "Update assumptions", "Prepare recommendation", "Publish summary"],
    "DIGITAL": ["Audit current pages", "Gather content owners", "Draft site structure", "Build page templates", "Migrate content", "Connect forms", "Test on mobile", "Fix accessibility issues", "Check redirects", "Review analytics setup", "Train editors", "Launch and monitor"],
    "ADMIN": ["Document current process", "List required records", "Draft new procedure", "Review with leadership", "Set up shared folders", "Create templates", "Train staff", "Run pilot", "Collect corrections", "Publish procedure", "Schedule reviews", "Close open requests"],
}

MILESTONES = ["Plan approved", "Halfway review", "Main deliverable complete", "Closeout"]

SUCCESS = {
    "YOUTH": "At least 80% completion and a 15-point average knowledge gain", "REALESTATE": "Delivered within 5% of budget with a yield on cost above 6%",
    "COMMUNITY": "Reach the target number of beneficiaries with partner satisfaction of 4 out of 5", "MARKETING": "Reach the registration target within the approved cost per registration",
    "ENERGY": "Documented recommendation with a payback estimate", "DIGITAL": "All priority pages live with no critical accessibility issues", "ADMIN": "Process in use by every department for two consecutive months",
}

NEXT_ACTIONS = {
    "YOUTH": "Confirm mentor schedule for next week", "REALESTATE": "Review latest contractor invoice", "COMMUNITY": "Confirm partner roles for the next event", "MARKETING": "Approve next batch of content",
    "ENERGY": "Validate savings assumptions with partner", "DIGITAL": "Close remaining test issues", "ADMIN": "Collect feedback from department leads",
}

COHORTS = [  # enrolled, attendance, completion, pre score, gain, satisfaction. Attendance improves while completion falls.
    ("Cohort 1", 28, .74, .893, 48, 21, 4.1), ("Cohort 2", 30, .79, .833, 49, 20, 4.2), ("Cohort 3", 29, .84, .759, 47, 21, 4.2), ("Cohort 4", 30, .88, .700, 50, 19, 4.0),
]
VENTURES = ["Neighborhood bakery box", "Repair and resale bikes", "Study-buddy service", "Upcycled clothing", "Local event photography", "Pet care network", "Plant subscription", "Phone repair help desk"]
WORKSHOPS = ["Idea to opportunity", "Knowing your customer", "Building a simple budget", "Making a prototype", "Marketing and sales", "Pitch and showcase"]

CAMPAIGNS = ["Meet the Mentors", "Cohort Enrollment Push", "Showcase Countdown", "MOREtv Trailer", "Success Snapshots", "Volunteer Call", "Behind the Scenes", "Neighborhood Voices"]
POST_TITLES = ["Behind the scenes at a workshop", "Three lessons from a young founder", "What happens in week one", "Meet our mentor", "Before and after: a first resume", "How to join the next cohort", "A morning on a field trip", "Questions we hear most", "Your guide to the resource hub", "Clip from the latest episode", "Volunteer spotlight", "This month in numbers"]

PROPERTIES = [
    ("Riverside Duplex", "Riverside", "Multi-family", "Closed", 210000, 145000, 46800, .05, 13900, 455000), ("Harbor Court Fourplex", "Harbor District", "Multi-family", "Due Diligence", 420000, 58000, 68400, .06, 21800, 610000),
    ("Maple Street House", "Northside", "Residential", "Closed", 165000, 92000, 27600, .04, 7600, 318000), ("Oakview Triplex", "Oakview", "Multi-family", "Closed", 248000, 78000, 45600, .05, 14200, 412000),
    ("Oak Street Lot", "Oakview", "Land", "Screening", 88000, 0, 0, 0, 1900, 120000), ("Mill Lane Storefront", "Old Mill", "Commercial", "Screening", 305000, 64000, 43200, .1, 16500, 430000),
    ("Cedar Row Townhouse", "Northside", "Residential", "Sourced", 192000, 31000, 24600, .05, 7900, 262000), ("Union Square Mixed Block", "Downtown", "Mixed use", "Screening", 690000, 120000, 104400, .08, 38600, 960000),
    ("Lakeshore Cottage Pair", "Lakeshore", "Residential", "Offer", 236000, 42000, 34800, .07, 10100, 338000), ("Foundry Lofts Unit 4", "Old Mill", "Residential", "Rejected", 174000, 22000, 18000, .06, 9900, 205000),
    ("Elm Corner Sixplex", "Eastgate", "Multi-family", "Due Diligence", 515000, 96000, 88200, .06, 27700, 760000), ("Station Road Office", "Downtown", "Commercial", "Rejected", 455000, 130000, 57600, .18, 31200, 560000),
    ("Garden Terrace Duplex", "Eastgate", "Multi-family", "Sourced", 228000, 36000, 37200, .05, 11800, 322000), ("Quarry Road Lot", "Westfield", "Land", "Sourced", 64000, 0, 0, 0, 1200, None),
    ("Birch Avenue Bungalow", "Westfield", "Residential", "Screening", 148000, 38000, 21000, .05, 6200, 226000), ("Market Hall Annex", "Downtown", "Mixed use", "Sourced", 380000, 150000, 66000, .1, 24800, None),
]

RESEARCH = [
    ("Rooftop solar on Oakview Triplex", "Solar", "Recommended", 42000, 6300, 31000, 4, "Roof is suitable and the incentive window is open."), ("Community solar subscription", "Solar", "Feasibility", 185000, 24500, 142000, 3, "Needs an anchor partner before land costs can be confirmed."),
    ("Battery storage for resource hub", "Storage", "Researching", 28000, 2100, None, 2, "Savings depend on the demand tariff."), ("Heat pump retrofit, Maple Street", "Heat pump", "Feasibility", 16500, 1950, None, 4, "Works with the existing electrical panel."),
    ("Building envelope sealing program", "Efficiency", "Recommended", 9800, 3400, None, 5, "Low cost and repeatable across the rental portfolio."), ("EV charging at Harbor Court", "EV charging", "Idea", 24000, None, None, 2, "Usage has not been estimated."),
    ("Smart thermostat rollout", "Efficiency", "Researching", 5200, 1500, None, 4, "Tenant consent process is still to be drafted."), ("Small wind at Quarry Road", "Solar", "Not pursued", 61000, 2900, 18000, 1, "Measured wind speed is too low."),
]

PARTNERS = [
    ("Northside Community Trust", "Community", "COMMUNITY", "Active", "Event space and volunteers"), ("Eastgate High School Network", "Education", "YOUTH", "Active", "Student referrals"), ("Harbor Credit Cooperative", "Business", "YOUTH", "Active", "Seed prizes and mentors"),
    ("City Neighborhoods Office", "Government", "COMMUNITY", "Active", "Permits and outreach"), ("Brightfield Solar Collective", "Energy", "ENERGY", "Prospective", "Feasibility data"), ("Lakeshore Food Bank", "Community", "COMMUNITY", "Active", "Food drive logistics"),
    ("Old Mill Makers Guild", "Business", "YOUTH", "Paused", "Workshop tools"), ("Regional Energy Institute", "Energy", "ENERGY", "Active", "Technical review"),
]

PAGES = ["Home", "About MORE", "Our Programs", "Youth Entrepreneurship", "Apply for a Cohort", "Community Garden Network", "Resource Hub", "Real Estate", "Available Rentals", "Green Energy", "MOREtv", "Episodes", "Events Calendar", "Volunteer", "Donate", "Partners", "Impact Reports", "News", "Contact", "Privacy Notice", "Careers", "Mentor With Us"]

ADMIN_ITEMS = [
    ("Prepare weekly leadership agenda", "Recurring responsibility", "Weekly", 3), ("Reconcile monthly expense records", "Recurring responsibility", "Monthly", 7), ("Back up shared documents", "Recurring responsibility", "Weekly", 1), ("Review insurance certificates", "Recurring responsibility", "Annually", 24),
    ("Submit quarterly grant report", "Deadline", "Quarterly", 12), ("Renew nonprofit registration", "Deadline", "Annually", 33), ("Renew software licenses", "Deadline", "Annually", -4), ("Publish annual report", "Deadline", "Annually", 48),
    ("New laptop for outreach team", "Internal request", "None", 6), ("Meeting room booking process", "Internal request", "None", -2), ("Access to shared drive for mentors", "Internal request", "None", 2), ("Update emergency contacts", "Internal request", "None", 15),
    ("Confirm partner agreement signatures", "Follow-up", "None", -6), ("Chase missing timesheets", "Follow-up", "None", 1), ("Send thank-you notes to sponsors", "Follow-up", "None", 9), ("Collect feedback on calendar rollout", "Follow-up", "None", 5),
]
