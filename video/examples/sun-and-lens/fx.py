
def sizz(d):t=tt(d);return norm(band(nz(d),2500,8000)*(.5+.5*rg.random(int(d*SR)))*np.minimum(1,t*3)*np.minimum(1,(d-t)*3))
add(.1,whoosh(1.2,120,700,.5),.08)
add(S[1]+.05,whoosh(.6,400,2400,.7),.12);add(S[1]+.62,click(2300),.14);add(W[1][5],sizz(1.0),.10)
add(W[2][4],sizz(1.3),.11);add(W[2][4],pop(),.12)
add(S[3]+.05,whoosh(.8,200,1800,.3),.14)
for i in range(5):add(W[4][3]-.15+i*.16,pop(),.10)
for i in range(20):add(W[4][7]-.15+i*.0375,tick(1500+50*i),.055)
add(W[4][15],click(1500),.10)
for i in range(4):add(S[7]+.05+i*.07,pop(),.09)
add(W[5][8],whoosh(.7,200,900,.3),.10)
q=W[6][5]-.1
while q<W[6][9]+.1:add(q,click(1500,.04),.10);q+=.13
add(W[6][9]+.12,bellr(.8),.11)
add(W[7][4]-.1,whoosh(.4,300,2400,.4),.13)
add(W[8][3],knock(300),.17);add(W[8][3]+.05,pop(),.10)
add(W[8][5],whoosh(.7,250,1500,.5),.09);add(W[8][5]+1.1,thud(.35),.20);add(W[8][5]+1.1,click(1100),.12)
add(W[8][9],scratch(.5),.06);add(W[8][9]+.5,bellr(.6),.08)
add(S[13],sizz(1.0),.10)
