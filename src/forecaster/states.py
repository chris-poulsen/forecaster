"""Names of the states and territories that the sources cover, and the regions they are in."""

STATES = dict(
    pair.split(":")
    for pair in (
        "AL:Alabama,AK:Alaska,AZ:Arizona,AR:Arkansas,CA:California,CO:Colorado,CT:Connecticut,"
        "DE:Delaware,DC:District of Columbia,FL:Florida,GA:Georgia,GU:Guam,HI:Hawaii,ID:Idaho,"
        "IL:Illinois,IN:Indiana,IA:Iowa,KS:Kansas,KY:Kentucky,LA:Louisiana,ME:Maine,"
        "MD:Maryland,MA:Massachusetts,MI:Michigan,MN:Minnesota,MS:Mississippi,MO:Missouri,"
        "MT:Montana,NE:Nebraska,NV:Nevada,NH:New Hampshire,NJ:New Jersey,NM:New Mexico,"
        "NY:New York,NC:North Carolina,ND:North Dakota,OH:Ohio,OK:Oklahoma,OR:Oregon,"
        "PA:Pennsylvania,PR:Puerto Rico,RI:Rhode Island,SC:South Carolina,SD:South Dakota,"
        "TN:Tennessee,TX:Texas,UT:Utah,VT:Vermont,VI:Virgin Islands,VA:Virginia,"
        "WA:Washington,WV:West Virginia,WI:Wisconsin,WY:Wyoming"
    ).split(",")
)

CENSUS_REGIONS = {
    "northeast": "CT ME MA NH NJ NY PA RI VT".split(),
    "midwest": "IL IN IA KS MI MN MO NE ND OH SD WI".split(),
    "south": "AL AR DE DC FL GA KY LA MD MS NC OK SC TN TX VA WV".split(),
    "west": "AK AZ CA CO HI ID MT NV NM OR UT WA WY".split(),
}
"""The four regions the Census Bureau groups states into. Territories belong to none."""

REGION_OF = {state: region for region, states in CENSUS_REGIONS.items() for state in states}
