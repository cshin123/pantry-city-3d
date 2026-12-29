import json,datetime,os
T=datetime.date(2026,12,27); d=lambda n:(T+datetime.timedelta(days=n)).isoformat()
G='g';ML='ml';C='cans'
I=[ # id,name,shelf,shape,qty,full,unit,step,low,expires,c1,c2,staple
('smoked-paprika','Smoked paprika','spices','shaker',38,50,G,5,10,d(420),'#c8361d','#f6dfb5',1),
('cumin','Cumin','spices','shaker',12,45,G,5,10,d(300),'#a8742c','#1d4e4a',1),
('cinnamon','Cinnamon','spices','shaker',30,55,G,5,10,d(510),'#8f4a22','#f3c9a0',0),
('oregano','Oregano','spices','shaker',9,15,G,2,4,d(210),'#5f8a3c','#f4ead0',0),
('chili-flakes','Chili flakes','spices','shaker',33,40,G,5,8,d(380),'#e0451f','#ffd64f',1),
('turmeric','Turmeric','spices','shaker',21,50,G,5,10,d(6),'#eba21a','#7a2b1c',0),
('peppercorns','Black pepper','spices','shaker',62,80,G,5,15,d(700),'#4a4038','#efe2c8',1),
('garlic-powder','Garlic powder','spices','shaker',5,60,G,5,12,d(240),'#ead9a8','#24485a',1),
('crushed-tomatoes','Crushed tomatoes','cans','can',4,6,C,1,2,d(520),'#d13a22','#d13a22',1),
('black-eyed-peas','Black-eyed peas','cans','can',3,4,C,1,1,d(610),'#e9d7ae','#f0dcae',0),
('chickpeas','Chickpeas','cans','can',2,4,C,1,2,d(430),'#e2a83a','#1f5b55',1),
('coconut-milk','Coconut milk','cans','can',2,3,C,1,1,d(300),'#f5efe0','#2f7f86',0),
('tuna','Tuna','cans','tin',5,6,C,1,2,d(800),'#23628a','#23628a',1),
('sweet-corn','Sweet corn','cans','can',0,3,C,1,1,None,'#f3c52e','#f3c52e',0),
('boiled-peanuts','Boiled peanuts','cans','can',3,4,C,1,1,d(5),'#8a5a34','#f4d9a6',0),
('black-beans','Black beans','cans','can',5,6,C,1,2,d(660),'#38273a','#c9432c',1),
('peach-preserves','Peach preserves','jars','jar',260,340,G,30,60,d(140),'#ff8a3d','#fff0d8',0),
('honey','Honey','jars','bear',300,450,G,30,80,d(900),'#f2a01e','#fdf0c8',0),
('peanut-butter','Peanut butter','jars','tub',220,500,G,30,100,d(160),'#b9702e','#d9482f',1),
('dill-pickles','Dill pickles','jars','jar',410,700,G,50,100,d(60),'#7ea23c','#f7f0d0',0),
('pecans','Georgia pecans','jars','canister',330,450,G,30,80,d(75),'#9a5a30','#f3dfba',0),
('dijon','Dijon mustard','jars','jar',90,215,G,15,40,d(-3),'#d9a928','#22383a',0),
('red-lentils','Red lentils','jars','canister',520,900,G,100,200,d(330),'#ee6f3c','#f9e9cf',1),
('olive-oil','Olive oil','oils','bottle',310,750,ML,30,150,d(260),'#a9a52a','#f4ecce',1),
('soy-sauce','Soy sauce','oils','bottle',180,300,ML,15,50,d(400),'#5a2a1a','#d9372a',1),
('cider-vinegar','Cider vinegar','oils','bottle',350,470,ML,15,80,d(640),'#dc8a2c','#f7e6c6',0),
('sesame-oil','Sesame oil','oils','bottle',60,250,ML,15,60,d(190),'#c4791f','#f2c230',1),
('maple-syrup','Maple syrup','oils','bottle',240,370,ML,30,60,d(480),'#a64a16','#fbeed8',0),
('veg-broth','Veggie broth','oils','carton',900,1000,ML,250,250,d(4),'#4f8a4a','#f8edd0',1),
('oat-milk','Oat milk','oils','carton',400,1000,ML,200,250,d(90),'#f1e4c9','#2f6f8a',1),
('rice','Long-grain rice','grains','canister',1450,2000,G,100,400,d(500),'#efe6cf','#2b6a5a',1),
('spaghetti','Spaghetti','grains','slim',400,500,G,100,150,d(560),'#1f5a78','#f7d870',1),
('penne','Penne','grains','slim',120,500,G,100,150,d(470),'#d9482f','#fdf0d2',1),
('flour','All-purpose flour','grains','sack',1700,2270,G,120,500,d(170),'#f3e8d3','#c93a2b',1),
('grits','Stone-ground grits','grains','sack',600,900,G,80,160,d(110),'#e8c26a','#28505c',0),
('oats','Rolled oats','grains','canister',700,1200,G,80,250,d(290),'#e2c08c','#b5412a',1),
('corn-flakes','Corn flakes','grains','box',210,500,G,40,100,d(45),'#f2b32a','#c5321f',0),
('pancake-mix','Pancake mix','grains','box',800,900,G,130,200,d(380),'#2f8f96','#fbe9c4',0)]
W=[]
for n,r in enumerate(I):
    k=dict(zip('name shelf shape qty full unit step low expires c1 c2 staple'.split(),r[1:])); k['staple']=bool(k['staple']); k['slot']=n; k['via']='sample'
    W.append({'op':'set','path':'items/'+r[0],'data':k})
R=[('hoppin-john',"Hoppin' John",35,4,"For New Year's Day luck. Simmer the rice in broth with the spices, then fold in the peas.",[('black-eyed-peas',2),('rice',300),('veg-broth',750),('smoked-paprika',4),('chili-flakes',1)]),
('peanut-noodles','Peanut noodles',15,2,'Boil the spaghetti. Loosen the peanut butter with soy, sesame oil and pasta water, then toss.',[('spaghetti',200),('peanut-butter',60),('soy-sauce',30),('sesame-oil',15),('chili-flakes',2)]),
('chickpea-curry','Coconut chickpea curry',30,4,'Toast the spices in oil, add tomatoes and coconut milk, then simmer the chickpeas until thick.',[('chickpeas',2),('coconut-milk',1),('crushed-tomatoes',1),('turmeric',5),('cumin',4),('rice',250)]),
('peach-oat-bars','Peach oat bars',45,9,'Rub the oats, flour and honey into a crumb, bake half as a base, then layer peach and the rest.',[('oats',200),('flour',150),('peach-preserves',180),('honey',60),('cinnamon',3),('pecans',60)])]
for i,t,m,s,n,u in R: W.append({'op':'set','path':'recipes/'+i,'data':{'title':t,'minutes':m,'serves':s,'how':n,'uses':[{'id':a,'amount':b} for a,b in u]}})
W.append({'op':'set','path':'meta/guide','data':{'about':'Pantry City inventory. One document per item in the items collection. The 3D page redraws live when a document changes.',
 'fields':{'name':'shown on the label','shelf':'spices | cans | jars | oils | grains','shape':'can | tin | box | slim | carton | sack | jar | canister | bottle | shaker | tub | bear','qty':'amount left, in unit','full':'amount when freshly stocked','unit':'g, ml, cans or any count','step':'one typical use','low':'at or below this it joins the shopping list, if staple is true','expires':'YYYY-MM-DD or null','c1':'package colour, hex','c2':'label or lid colour, hex','staple':'true to restock automatically on the shopping list','slot':'order on the shelf, a number','via':'tap | photo | text | claude','at':'milliseconds since 1970 of the last change'},
 'toUse':'Lower qty with an update of qty, via and at. Set qty to 0 when it runs out, and keep the document so the lot shows as empty.','toRestock':'Raise qty, raise full if qty is now larger, and set the new expires date.','toAdd':'Set items/<short-name-with-hyphens> with every field above.'}})
os.makedirs('seed',exist_ok=True); json.dump(W,open('seed/all.json','w'))
# The same stock for copies opened outside Claude. "days" counts from the day it is opened, so it never goes stale.
def fresh(d): d=dict(d); e=d.pop('expires'); d['days']=None if e is None else (datetime.date.fromisoformat(e)-T).days; return d
pick=lambda kind:{w['path'].split('/')[1]:w['data'] for w in W if w['path'].startswith(kind+'/')}
json.dump({'items':{k:fresh(v) for k,v in pick('items').items()},'recipes':list(pick('recipes').values())},open('site/demo.json','w'),separators=(',',':'))
