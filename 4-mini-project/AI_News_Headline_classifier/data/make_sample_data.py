"""Builds data/headlines.csv (synthetic) and data/ground_truth.csv (expected labels).

All headlines are invented for this exercise: no real people, no real
organisations, no personal or confidential data.
Run:  python data/make_sample_data.py
"""
import csv
from datetime import datetime, timedelta
from pathlib import Path

# (category, headline, snippet, clickbait, satire)
ROWS = [
 # ---------------- Politics ----------------
 ("Politics","Parliament passes national transport funding bill by 212 votes to 187","The bill sets aside money for rail and bus upgrades over five years.",0,0),
 ("Politics","Transport funding bill clears Parliament after close vote","Reports differ on the final margin of the vote.",0,0),
 ("Politics","Opposition party asks for early review of transport funding bill","The party said it wants the spending checked after one year.",0,0),
 ("Politics","City council approves new housing zoning rules","The rules allow apartment buildings near transit stations.",0,0),
 ("Politics","Election commission announces voter registration deadline","Residents have until the end of next month to register.",0,0),
 ("Politics","Foreign ministers from three nations meet to discuss trade routes","The talks were held in a neutral venue and lasted two days.",0,0),
 ("Politics","Governor signs state budget for the coming fiscal year","The budget totals 48 billion and takes effect on the first of next month.",0,0),
 ("Politics","Senate committee hears testimony on data privacy proposal","Technology firms and consumer groups gave evidence to the committee.",0,0),
 ("Politics","Mayor unveils plan to extend public library opening hours","Branches would open until 9 pm on weekdays under the plan.",0,0),
 ("Politics","Two parties agree on coalition framework after a week of talks","The agreement covers education and health spending.",0,0),
 ("Politics","Court upholds ruling in municipal water rate dispute","The court said the city followed its own pricing rules.",0,0),
 ("Politics","Ministry publishes draft rules for drone registration","Public comments on the draft are open for 30 days.",0,0),
 ("Politics","Local election turnout reported at 58 percent","Officials said turnout was higher than in the previous local vote.",0,0),
 ("Politics","Lawmakers debate changes to retirement age proposal","The proposal would raise the retirement age by one year by 2032.",0,0),
 ("Politics","Delegation visits neighbouring region to discuss border crossing hours","Both sides agreed to meet again next quarter.",0,0),
 ("Politics","Government releases annual report on public service hiring","The report lists 12,400 new public service posts filled this year.",0,0),
 ("Politics","Regional assembly votes to extend school meal programme","The programme will now run for an additional two school years.",0,0),
 ("Politics","Census results will be published in March, officials say","The statistics office said data collection has finished.",0,0),
 ("Politics","Local council announces plan to replace all roads with slightly better roads","The council said the new roads will be 'roughly one percent smoother'. Residents were not available for comment.",0,1),
 ("Politics","You won't believe which bill lawmakers quietly passed last night","The article does not say which bill was passed.",1,0),
 # ---------------- Business ----------------
 ("Business","Northbridge retailer reports 12% rise in quarterly sales","The company credited strong online orders for the increase.",0,0),
 ("Business","Northbridge quarterly sales up 9%, analysts note slower growth","Analysts said growth slowed compared with the previous quarter.",0,0),
 ("Business","Central bank holds interest rates steady at 4.5 percent","The bank said it will review the decision at its next meeting.",0,0),
 ("Business","Harbor Freight Lines to add 300 jobs at new logistics hub","Hiring will begin next month at the hub near the port.",0,0),
 ("Business","Unemployment rate falls to 5.1 percent, statistics office says","The office said the figure is down from 5.3 percent last month.",0,0),
 ("Business","Brightleaf Foods recalls canned soup over labelling error","The company said the cans did not list a common allergen.",0,0),
 ("Business","Airline passenger numbers rise 6 percent year on year","Airports reported busier terminals through the summer period.",0,0),
 ("Business","Bakery chain Rolling Pin opens 14 new stores this year","The chain now operates in 9 cities.",0,0),
 ("Business","Oil price edges higher as stockpiles fall","Benchmark crude rose by 1.2 percent during the trading session.",0,0),
 ("Business","Housing starts decline for third straight month","Builders cited higher material costs.",0,0),
 ("Business","Local farmers' cooperative signs export deal for citrus","The deal covers 5,000 tonnes of fruit over two seasons.",0,0),
 ("Business","Bluepeak Energy announces merger with Solaris Power","The companies said the deal is subject to regulator approval.",0,0),
 ("Business","Consumer prices rise 3.4 percent in the past year","Food and housing costs made the largest contribution.",0,0),
 ("Business","Startup Gridly raises 25 million in funding round","The money will be used to expand its delivery network.",0,0),
 ("Business","Shipping costs ease as port backlog clears","Container waiting times fell by about a third.",0,0),
 ("Business","Mall operator reports lower foot traffic in third quarter","Visitor numbers fell 4 percent compared with last year.",0,0),
 ("Business","This one weird trick will cut your electricity bill in half","The article promotes a product and gives no figures.",1,0),
 ("Business","Area man's savings plan will leave bankers SPEECHLESS","The snippet does not describe the plan.",1,0),
 ("Business","Nation's economists agree economy is 'fine, probably'","The report is a humorous column rather than a news story.",0,1),
 # ---------------- Tech ----------------
 ("Tech","Nova Mobile launches new smartphone with 50-megapixel camera","The phone goes on sale next week.",0,0),
 ("Tech","Security researchers report flaw in popular router firmware","The vendor has released an update to fix the issue.",0,0),
 ("Tech","Open-source group releases version 3.0 of data analysis library","The release adds faster table operations.",0,0),
 ("Tech","Cloud provider restores service after two-hour outage","The company said a configuration change caused the outage.",0,0),
 ("Tech","Chipmaker unveils processor designed for low-power laptops","The company said battery life could improve by 20 percent.",0,0),
 ("Tech","University team builds language model for regional dialects","The model was trained on public text from local news sites.",0,0),
 ("Tech","Messaging app adds end-to-end encryption for group calls","The feature will roll out to all users over the coming weeks.",0,0),
 ("Tech","Electric scooter maker recalls 2,000 units over battery fault","Owners are asked to stop using the affected scooters.",0,0),
 ("Tech","Video platform updates rules on AI-generated content","Creators must now label content made with AI tools.",0,0),
 ("Tech","Software firm confirms data breach affecting 40,000 accounts","The company said passwords were stored in encrypted form.",0,0),
 ("Tech","Regional telecom switches on 5G in five more towns","Coverage maps were updated on the company website.",0,0),
 ("Tech","Smartwatch maker adds sleep tracking feature in latest update","The update is available on all current models.",0,0),
 ("Tech","Browser maker releases tool to block third-party trackers","The tool is turned on by default for new installs.",0,0),
 ("Tech","School district pilots coding classes for ten-year-olds","Twelve schools will take part in the pilot.",0,0),
 ("Tech","Satellite internet provider expands service to rural areas","Sign-ups open next month in 20 districts.",0,0),
 ("Tech","10 phone settings you are probably getting wrong","The list is promoted with no detail in the snippet.",1,0),
 ("Tech","This app will change your life FOREVER","The snippet does not say what the app does.",1,0),
 ("Tech","New phone update adds one extra emoji, world reportedly 'coping'","The piece is a humour column about a minor software update.",0,1),
 # ---------------- Sports ----------------
 ("Sports","Rovers beat United 2-1 in league opener","Rovers scored the winner in the 78th minute.",0,0),
 ("Sports","United lose 2-1 at Rovers after late penalty","The match ended with a penalty awarded in stoppage time.",0,0),
 ("Sports","Sprinter Amara Okoye wins 100 metres at national championships","She finished in 10.9 seconds.",0,0),
 ("Sports","City Hawks sign veteran guard on two-year contract","The club said the contract starts next season.",0,0),
 ("Sports","Cricket board names squad for upcoming home series","Three uncapped players were included in the squad.",0,0),
 ("Sports","Marathon organisers expect 15,000 runners on Sunday","Roads along the route will close from 6 am.",0,0),
 ("Sports","Coach Elena Park steps down after five seasons","The club said a successor will be announced soon.",0,0),
 ("Sports","Tennis seed Lukas Brandt reaches semi-finals in straight sets","He won 6-3, 6-4 against an unseeded opponent.",0,0),
 ("Sports","Women's national team qualifies for continental tournament","The team secured qualification with a 1-0 win.",0,0),
 ("Sports","League announces new schedule with earlier kickoff times","Matches will start at 6 pm on weekdays.",0,0),
 ("Sports","Swimmer sets national record in 200 metre freestyle","The previous record had stood for seven years.",0,0),
 ("Sports","Basketball finals game one moved to Friday because of venue repairs","Ticket holders will be contacted by email.",0,0),
 ("Sports","Cycling race stage cancelled due to heavy rain","Organisers said rider safety was the reason.",0,0),
 ("Sports","Youth football programme enrols 3,000 children this season","The programme runs in 40 local clubs.",0,0),
 ("Sports","Golfer finishes two strokes behind leader after third round","The final round is scheduled for Sunday.",0,0),
 ("Sports","You'll never guess what this striker did after scoring","The article does not describe what happened.",1,0),
 ("Sports","Fans STUNNED by what happened at the end of the match","The snippet gives no details of the match.",1,0),
 ("Sports","Local team vows to 'try winning' next season","The item is a parody sports column.",0,1),
 # ---------------- Science ----------------
 ("Science","Researchers detect new species of frog in mountain forest","The team described the species in a journal paper.",0,0),
 ("Science","Space agency schedules lunar orbiter launch for March","The launch window opens on the 4th of the month.",0,0),
 ("Science","Study links regular walking with lower blood pressure","The study followed 2,000 adults for three years.",0,0),
 ("Science","Astronomers observe unusual brightening in distant galaxy","The observation was made using a ground-based telescope.",0,0),
 ("Science","Ocean survey finds plastic particles at record depth","Samples were collected at a depth of 6,000 metres.",0,0),
 ("Science","Vaccine trial reports results in 5,000 volunteers","Researchers said further analysis will follow.",0,0),
 ("Science","Glacier retreat measured at 40 metres this year","Scientists used satellite images to measure the change.",0,0),
 ("Science","Physicists test new method for detecting dark matter","The method uses a cooled crystal detector.",0,0),
 ("Science","Botanists catalogue 120 plant species in coastal reserve","The survey took place over two summers.",0,0),
 ("Science","Archaeologists uncover ancient pottery workshop","The workshop is dated to roughly 2,000 years ago.",0,0),
 ("Science","Weather service reports hottest October on record","Average temperature was 1.8 degrees above the long-term mean.",0,0),
 ("Science","Engineers test wind turbine blades made from recycled material","The blades passed a 12-month stress test.",0,0),
 ("Science","Nutrition study finds no link between coffee and sleep loss","The study covered 800 adult participants.",0,0),
 ("Science","Marine biologists tag 30 sea turtles to track migration","Tags will send location data for up to a year.",0,0),
 ("Science","Seismologists record minor earthquake near coastal town","No damage or injuries were reported.",0,0),
 ("Science","Scientists are STUNNED by what they found under the ice","The article does not say what was found.",1,0),
 ("Science","Doctors hate this simple morning habit","The snippet gives no study or data.",1,0),
 ("Science","Scientists confirm that Mondays are, in fact, the worst","The item is a humour column.",0,1),
 # ---------------- Entertainment ----------------
 ("Entertainment","Film festival announces opening night movie and jury","The festival begins on the 14th and runs for ten days.",0,0),
 ("Entertainment","Singer Mira Vale releases third studio album","The album has twelve tracks and a tour is planned.",0,0),
 ("Entertainment","Streaming series renewed for a second season","The first season had eight episodes.",0,0),
 ("Entertainment","Theatre company stages outdoor play in city park","Performances run on weekends until the end of the month.",0,0),
 ("Entertainment","Author's debut novel tops bestseller list for second week","The novel is set in a fishing village.",0,0),
 ("Entertainment","Museum opens exhibition of 19th-century photography","The exhibition includes 150 prints.",0,0),
 ("Entertainment","Actor Daniel Reyes cast in upcoming historical drama","Filming starts in the spring.",0,0),
 ("Entertainment","Video game studio announces release date for adventure title","The game will be available on three platforms.",0,0),
 ("Entertainment","Documentary about river conservation wins audience award","The award was presented at a regional festival.",0,0),
 ("Entertainment","Music festival adds three headline acts to line-up","Tickets for the festival went on sale this morning.",0,0),
 ("Entertainment","Comedy tour adds extra dates after tickets sell out","Seven new shows were added in five cities.",0,0),
 ("Entertainment","Animated film earns 40 million in opening weekend","The studio said it is the highest opening for the year.",0,0),
 ("Entertainment","Local choir to perform at national arts gala","The choir has 60 members.",0,0),
 ("Entertainment","Radio drama series returns after ten-year break","New episodes air weekly from next month.",0,0),
 ("Entertainment","Art gallery sells painting at auction for 2.3 million","The painting was sold to a private bidder.",0,0),
 ("Entertainment","Celebrity's outfit leaves fans absolutely speechless","The snippet does not describe the outfit.",1,0),
 ("Entertainment","What this actor looks like now will SHOCK you","The article gives no concrete information.",1,0),
 ("Entertainment","Reality show contestant bravely wins argument with toaster","The item is a satirical piece.",0,1),
 # ---------------- Other ----------------
 ("Other","Road closures planned in city centre this weekend","The closures are for a community street fair.",0,0),
 ("Other","Local library hosts free workshop on family history research","The workshop runs on Saturday morning.",0,0),
 ("Other","Fire crews rescue family from flooded basement","No injuries were reported.",0,0),
 ("Other","Heavy rain warning issued for northern districts","The warning is in effect until Wednesday evening.",0,0),
 ("Other","Volunteers plant 1,000 trees along riverbank","The event was organised by a neighbourhood association.",0,0),
 ("Other","Bus route 14 to be rerouted during bridge repairs","The reroute starts on Monday and lasts three weeks.",0,0),
 ("Other","School reopens after water supply fault fixed","Classes resumed on Thursday morning.",0,0),
 ("Other","Community kitchen serves 500 meals during holiday week","The kitchen relies on volunteer cooks.",0,0),
 ("Other","Police ask for information about stolen bicycle thefts","Several thefts were reported near the railway station.",0,0),
 ("Other","Hospital opens new visitor parking area","The area has 200 spaces.",0,0),
 ("Other","Town celebrates 150th anniversary with parade","The parade route runs along the main street.",0,0),
 ("Other","Missing hiker found safe after overnight search","Rescue teams located the hiker on Saturday morning.",0,0),
 ("Other","Lost property office to move to new address next month","The new office is near the central station.",0,0),
 ("Other","Pet shelter reports record number of adoptions","The shelter placed 320 animals this year.",0,0),
 ("Other","Man discovers unexpected secret in his own kitchen","The snippet gives no details.",1,0),
 ("Other","Neighbour's lawn declared 'a bit overgrown' in shocking report","The item is a satirical piece.",0,1),
]

# exact / near duplicates added on purpose (to test pandas de-duplication)
DUPLICATES = [
    "Central bank holds interest rates steady at 4.5 percent",
    "CENTRAL BANK HOLDS INTEREST RATES STEADY AT 4.5 PERCENT!",
    "Election commission announces voter registration deadline",
    "Rovers beat United 2-1 in league opener.",
    "Study links regular walking with lower blood pressure",
    "Cloud provider restores service after two-hour outage",
    "Pet shelter reports record number of adoptions",
]
SOURCES = ["Daily Ledger", "Metro Wire", "The Courier", "Open Press", "Evening Standard Sample",
           "Regional Post", "NewsDesk Sample"]


def main():
    out = Path(__file__).parent
    base = datetime(2026, 12, 7, 5, 30)
    rows, truth = [], []
    n = 0
    for i, (cat, headline, snippet, cb, sat) in enumerate(ROWS):
        n += 1
        hid = f"h{n:03d}"
        # same-event pairs come from different outlets on purpose
        source = SOURCES[(i * 3 + n) % len(SOURCES)]
        rows.append([hid, (base + timedelta(minutes=7 * n)).strftime("%Y-%m-%d %H:%M"),
                     source, headline, snippet])
        truth.append([hid, cat, cb, sat])
    for text in DUPLICATES:
        n += 1
        hid = f"h{n:03d}"
        orig = next((r for r in ROWS if r[1].lower().rstrip('.!') == text.lower().rstrip('.!')), None)
        snippet = orig[2] if orig else ""
        rows.append([hid, (base + timedelta(minutes=7 * n)).strftime("%Y-%m-%d %H:%M"),
                     SOURCES[(n * 2) % len(SOURCES)], text, snippet])
        truth.append([hid, orig[0] if orig else "Other", 0, 0])
    with open(out / "headlines.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["headline_id", "published_at", "source", "headline", "snippet"])
        w.writerows(rows)
    with open(out / "ground_truth.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["headline_id", "expected_category", "expected_clickbait", "expected_satire"])
        w.writerows(truth)
    print(f"wrote {len(rows)} rows")


if __name__ == "__main__":
    main()
