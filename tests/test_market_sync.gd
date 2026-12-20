extends "res://tests/test_online_boss.gd"
## Run via server/test_market_sync.sh. Columns are actor, operation, ID, quantity, price,
## gold, held guards, open orders [id,owner,units,price,sell], traded units and proceeds.
const STEPS := [
	[0,"sell",0,5,10,[500,500,500],[4,9,9],[[1,0,5,10,true]],0,0],
	[1,"sell",0,4,9,[500,500,500],[4,5,9],[[1,0,5,10,true],[2,1,4,9,true]],0,0],
	[0,"edit",1,6,9,[500,500,500],[3,5,9],[[2,1,4,9,true],[3,0,6,9,true]],0,0],
	[2,"buy",0,6,11,[518,536,446],[3,5,15],[[3,0,4,9,true]],6,54],
	[2,"buy",0,4,5,[518,536,426],[3,5,15],[[3,0,4,9,true],[5,2,4,5,false]],6,54],
	[1,"buy",0,2,6,[518,524,426],[3,5,15],[[3,0,4,9,true],[5,2,4,5,false],[6,1,2,6,false]],6,54],
	[2,"edit",5,5,6,[518,524,416],[3,5,15],[[3,0,4,9,true],[6,1,2,6,false],[7,2,5,6,false]],6,54],
	[0,"edit",3,4,6,[542,524,416],[3,7,17],[[7,2,3,6,false]],10,78],
	[2,"cancel",7,0,0,[542,524,434],[3,7,17],[],10,78],
	[1,"sell",0,3,8,[542,524,434],[3,4,17],[[9,1,3,8,true]],10,78],
	[2,"fill",9,1,8,[542,532,426],[3,4,18],[[9,1,2,8,true]],11,86],
	[1,"cancel",9,0,0,[542,532,426],[3,6,18],[],11,86]
]
var role:int
var folder:String
var panel
var bag
var product := {"key":"straight_guard","tier":1}

func barrier(step:int) -> bool:
	var path := folder+"/"+str(step)+"-"
	FileAccess.open(path+str(role),FileAccess.WRITE).close()
	for i in 900:
		if FileAccess.file_exists(path+"0") and FileAccess.file_exists(path+"1") and FileAccess.file_exists(path+"2"): return true
		await physics_frame
	return false

func matches(s:Array) -> bool:
	var snap:Dictionary = bag.snapshot
	var orders:Dictionary = snap.auction.orders
	if snap.gold!=s[5][role] or snap.slots["18"].count!=s[6][role] or orders.size()!=s[7].size(): return false
	var sizes := [0,0]
	for o in s[7]:
		if not orders.has(o[0]): return false
		var row:Dictionary = orders[o[0]]
		if row.mine!=(role==o[1]) or row.count!=o[2] or row.price!=o[3] or row.sell!=o[4]: return false
		sizes[0 if row.sell else 1]+=1
	for i in 2:
		var col=panel.order_book.columns[i]
		if col.get_child_count()!=maxi(1,sizes[i]):return false
		if (col.get_child(0) is Label)!=(sizes[i]==0):return false
		var expected:Array=s[7].filter(func(o): return o[4]==(i==0))
		expected.sort_custom(func(a,b):
			if a[3]==b[3]: return a[0]<b[0]
			return a[3]<b[3] if i==0 else a[3]>b[3])
		for index in expected.size():
			var line=col.get_child(index)
			var order=expected[index]
			if line.get_child(0).text!=str(order[3]) or line.get_child(1).text!=str(order[2]):return false
			if (line.get_child(2).text=="Mine")!=(role==order[1]):return false
	if not panel.chart.data:return false
	var units:=0
	var gold:=0
	for p in panel.chart.data.points:
		units+=p.units
		gold+=p.gold
	return units==s[8] and gold==s[9]

func run() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--role="):role=int(arg.trim_prefix("--role="))
		if arg.begins_with("--sync="):folder=arg.trim_prefix("--sync=")
	game=load("res://game.tscn").instantiate()
	root.add_child(game)
	current_scene=game
	await create_timer(.8).timeout
	first=game.player.network
	if not await login(first,"town"+str(role)):return fail("Login")
	await create_timer(.8).timeout
	panel=game.town_services.auction
	bag=first.state.inventory
	panel.open("browse")
	panel._select(product,false)
	await create_timer(.6).timeout
	if not await barrier(-1):return fail("Missing client")
	var impaired := "--impaired" in OS.get_cmdline_user_args()
	for i in STEPS.size():
		var s:Array=STEPS[i]
		# A passive observer misses the only history update while the fill commits.
		if impaired and i==10 and role==0:
			var marker:=FileAccess.open(folder+"/cut"+str(role),FileAccess.WRITE)
			marker.store_string("observe")
			marker.close()
		if impaired and i==10 and not await barrier(14):return fail("Observer sync")
		if role==s[0]:
			match s[1]:
				"sell":panel._select(bag.snapshot.slots["18"].merged({"src":"18"}),true)
				"buy":panel._select(product,false)
				"edit":panel._edit(s[2])
				"fill":panel._fill(s[2])
				"cancel":panel._cancel_order(s[2])
			if s[1]!="cancel":
				panel.price.text=str(s[4])
				panel.qty.text=str(s[3])
				panel._summary()
				panel._ask()
			if not panel.confirm.visible:return fail("Missing confirmation "+str(i))
			panel.confirm.hide()
			var original: Dictionary=panel.pending.duplicate()
			if impaired and i in [0,2,3,7,8,10]:
				var before := i==0
				var resumes:int=first.resumed
				var marker:=FileAccess.open(folder+"/cut"+str(role),FileAccess.WRITE)
				marker.store_string("before" if before else str(original.rev))
				marker.close()
				panel._execute()
				for j in 540:
					if first.resumed>resumes and bag.remote.revision>=0 and not first.retry_until:break
					await physics_frame
				if first.resumed==resumes or bag.remote.pending>=0:return fail("Resume failed "+str(i))
				if panel.page!=3 or not panel.pending.is_empty() or not panel.submit.disabled:
					return fail("Interrupted transaction retained a pending confirmation")
				if bag.snapshot.rev!=original.rev+int(not before):return fail("Wrong revision "+str(i))
				# Replay the exact original command, never a new command at a fresh revision.
				if bag.auction(original)!="Waiting for server.":return fail("Replay unavailable")
				var reply:String=await bag.remote.completed
				if before and reply!="":return fail("Undelivered request rejected "+reply)
				if not before and not reply.contains("Bag changed"):return fail("Duplicate accepted "+reply)
				print("RECOVERED ",i," ",reply)
			else:
				await panel._execute()
			panel._select(product,false)
		for j in 480:
			if matches(s): break
			await physics_frame
		if not matches(s):return fail("Mismatch "+str(i)+" "+str([bag.snapshot.gold,bag.snapshot.slots["18"],bag.snapshot.auction,panel.chart.data]))
		if i==2 and role==1:
			# Leave a separate bid awaiting confirmation while our sale fills.
			panel.price.text="2"
			panel._summary()
			panel._ask()
			if not panel.confirm.visible:return fail("Could not stage pending bid")
		if i==3 and role==1:
			if panel.confirm.visible or panel.draft.rev!=bag.snapshot.rev or panel.price.text!="2":
				return fail("Passive fill did not invalidate the confirmation and preserve the draft")
		if impaired and i==10 and role==0 and first.resumed<4:return fail("Observer did not resume")
		if role==0:
			var checkpoint:=FileAccess.open(folder+"/db"+str(i),FileAccess.WRITE)
			checkpoint.store_string(JSON.stringify(s.slice(5)))
			checkpoint.close()
			for j in 300:
				if FileAccess.file_exists(folder+"/ok"+str(i)):break
				await physics_frame
			if not FileAccess.file_exists(folder+"/ok"+str(i)):return fail("Database mismatch")
		print("STEP ",i)
		if not await barrier(i):return fail("Peer failed at "+str(i))
	# Both buyers commit the same last unit from a previously observed book.
	if role==0:
		var sale=bag.item_intent("18").merged({"action":"auction_create","key":"straight_guard","tier":1,"count":1,"price":7,"sell":true})
		if bag.auction(sale)!="Waiting for server." or await bag.remote.completed!="":return fail("Race listing")
	for j in 480:
		if bag.snapshot.auction.orders.has(10):break
		await physics_frame
	if not bag.snapshot.auction.orders.has(10) or not await barrier(12):return fail("Missing race offer")
	var won:=false
	if role!=0:
		var intent={"action":"auction_fill","id":10,"count":1,"rev":bag.snapshot.rev}
		if bag.auction(intent)!="Waiting for server.":return fail("Race submit")
		var error:String=await bag.remote.completed
		won=error.is_empty()
		if not won and not error.contains("no longer available"):return fail(error)
	var end:Array=STEPS.back().duplicate(true)
	end[5][0]+=7
	end[6][0]-=1
	if won:
		end[5][role]-=7
		end[6][role]+=1
	end[8]=12
	end[9]=93
	for j in 240:
		if matches(end):break
		await physics_frame
	if not matches(end) or not await barrier(13):return fail("Race settlement")
	print("PASS market ",role," bought last unit=",won)
	first.socket.close()
	unload_current_scene()
	await create_timer(.3).timeout
	quit()
