extends Node
## Looks for a newer game at startup, downloads the changed files and restarts.
## updater.gd loads them at the next start. These updates stay in the player's own
## data folder and are the same on every system.
##
## Godot itself, project.godot and updater.gd are read before any update is loaded.
## When one of them changes, the release is a program update: _install puts
## everything into the installed game. Without write access there, or on a system
## without a program in the list, players get the download page.
const Style := preload("res://scripts/rpg_skin.gd")
const SITE := "https://mmobpg.invoid.si"
const FEED := SITE+"/downloads/updates/"
## latest.json is signed with the key that belongs to this one, and it names the
## checksum of every update. Nothing else gets loaded.
const KEY := """-----BEGIN PUBLIC KEY-----
MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAqXkIc9utU+j9a9PpRhuM
FfeGKX9IuFS8HcgxU7oj9ASOQq6nR/w473WkM7r2wQzLVCmEgb3UOgRzFlcTqcb7
IF7wiNOQUtk3YoNg+cPySyABuLWabWuzbEfQzV1s2jO960XIRaU6sREjSdsddby8
yr3PV9rxkK4IGa2z4h9nTXZuQVqHzCjK1SsqnhzHW0HF/JZxetUy7ljFaGUybBcU
78RLFb9xSGUZKFqZP4hj2gk8puQcUZvBFos7EqjHM47t9d7QSrbBopUDK7e53TLX
fqkkU9k5EPOHx3xH8OOzDj81BjWcayMSzWQMN1nJO5itl9EMwZnoZ05pz14D/nia
bxWzAN+XCCeht6q/GGKIsUe8MKJTDe0+P9dkEbLxoN2GV8vxPlDDvf3KakDgLLMr
iLV4H+j1FhbxYNz1EHelmmnakwtFTaV2ZhCBT6sZr4egUE3T0Tyi6+reTruT1qW6
DIE9hNdBcnW2piuEV4x7JfVk9mYCcjVoupy9UsfKY7etAgMBAAE=
-----END PUBLIC KEY-----"""
var feed := FEED
var splash: CanvasLayer
var row: HBoxContainer
var skipped := false
var retry := false
signal pressed(choice: String)

## False when the game must not go on: it restarts, or is too old to play.
func run(over: CanvasLayer) -> bool:
	var updater := get_node("/root/Updater")
	if not updater.enabled:
		return true
	splash = over
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--updates="):
			feed = arg.trim_prefix("--updates=")
	splash.update_stage("Looking for updates",0)
	var latest := await _latest()
	if latest.is_empty() or int(latest.build) <= updater.build:
		return true
	var required: bool = updater.build < int(latest.oldest)
	row = HBoxContainer.new()
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	row.add_theme_constant_override("separation",16)
	splash.tray.add_child(row)
	if updater.build < int(latest.from):
		return await _full(required)
	# "--updated": we just restarted for this and still run the old game.
	if int(latest.build) == int(updater.state.bad) or "--updated" in OS.get_cmdline_user_args():
		var go_on := await _full(required,true)
		if not retry:
			return go_on
		updater.state.bad = 0
		updater.save()
	var downloads := []
	var target := 0
	for entry in latest.patches:
		if entry.build > updater.build:
			# Not named .pck, so that updater.gd never loads it like other updates.
			downloads.append({"from":"%d.pck" % int(entry.build),"to":_file(int(entry.build),entry.program),"size":entry.size,"sha256":entry.sha256})
			if entry.program:
				target = int(entry.build)
	var program := {}
	if target > 0:
		program = latest.programs.get(OS.get_name(),{})
		if program.is_empty() or not _writable():
			return await _full(required)
		if FileAccess.get_sha256(updater.program) == program.sha256:
			program = {}
		elif not program.has("file"):
			return await _full(required)
		else:
			downloads.append({"from":program.file,"to":updater.FOLDER+"program","size":program.size,"sha256":program.packed})
	while true:
		if not required:
			_button("Skip","skip")
			pressed.connect(func(_choice: String) -> void: skipped = true,CONNECT_ONE_SHOT)
		var error := await _download(downloads)
		_clear()
		if error.is_empty():
			break
		if skipped or not required:
			return true
		if await _ask(error+" This version is too old to play without the update.",{"retry":"Try again","quit":"Quit"}) == "quit":
			get_tree().quit()
			return false
	if target > 0 and not await _install(target,program):
		return await _full(required)
	splash.update_stage("Restarting",100)
	updater.restart(["--updated"])
	return false

func _latest() -> Dictionary:
	var http := HTTPRequest.new()
	http.timeout = 6
	http.body_size_limit = 1<<20
	add_child(http)
	if http.request(feed+"latest.json") != OK:
		return {}
	var reply: Array = await http.request_completed
	http.queue_free()
	if reply[0] != HTTPRequest.RESULT_SUCCESS or reply[1] != 200:
		return {}
	var signed: Variant = JSON.parse_string(reply[3].get_string_from_utf8())
	if not signed is Dictionary or not signed.get("latest") is String or not signed.get("signature") is String:
		return {}
	var key := CryptoKey.new()
	key.load_from_string(KEY,true)
	if not Crypto.new().verify(HashingContext.HASH_SHA256,signed.latest.sha256_buffer(),Marshalls.base64_to_raw(signed.signature),key):
		push_warning("The update list is not signed by us")
		return {}
	var latest: Variant = JSON.parse_string(signed.latest)
	return latest if latest is Dictionary else {}

func _file(number: int, program: bool) -> String:
	return get_node("/root/Updater").patch(number)+(".program" if program else "")

## Whether we may change the installed game.
func _writable() -> bool:
	var updater := get_node("/root/Updater")
	if not FileAccess.file_exists(updater.pack_path()) or FileAccess.open(updater.pack_path(),FileAccess.READ_WRITE) == null:
		return false
	return FileAccess.open(updater.program+".new",FileAccess.WRITE) != null

## Puts all updates up to `target` into the installed game, and the new program if
## there is one. The game's files go behind the present ones in the pack, with a new
## list of files. Until the last step, which points to that list, the installed game
## is unchanged, and pointing back undoes it. Games still running are not disturbed.
func _install(target: int, program: Dictionary) -> bool:
	var updater := get_node("/root/Updater")
	splash.update_stage("Installing update",0)
	await get_tree().process_frame
	if not program.is_empty():
		var bytes := FileAccess.get_file_as_bytes(updater.FOLDER+"program").decompress_dynamic(1<<30,FileAccess.COMPRESSION_GZIP)
		var fresh: String = updater.program+".new"
		var file := FileAccess.open(fresh,FileAccess.WRITE)
		if file == null or not file.store_buffer(bytes):
			return false
		file.close()
		if FileAccess.get_sha256(fresh) != program.sha256:
			return false
		if OS.get_name() != "Windows" and FileAccess.set_unix_permissions(fresh,0x1ed) != OK: # rwxr-xr-x
			return false
	var pack := FileAccess.open(updater.pack_path(),FileAccess.READ_WRITE)
	if pack == null:
		return false
	var length := pack.get_length()
	var old := _directory(pack)
	var directory := await _append(pack,old,target)
	if directory == 0:
		pack.resize(length)
		return false
	updater.state.undo = {"directory":old.start,"program":not program.is_empty()}
	updater.state.tries = 0
	updater.save()
	if not program.is_empty() and not updater.swap(updater.program,".new",".old"):
		pack.resize(length)
		updater.state.undo = {}
		updater.save()
		return false
	pack.seek(updater.DIRECTORY)
	pack.store_64(directory)
	pack.close()
	return true

## Where the new list of files starts, or 0 when something went wrong.
func _append(pack: FileAccess, old: Dictionary, target: int) -> int:
	var updater := get_node("/root/Updater")
	if old.is_empty():
		return 0
	var files: Dictionary = old.files
	pack.seek_end()
	for number in range(updater.installed+1,target+1):
		var path := _file(number,true)
		if not FileAccess.file_exists(path):
			path = _file(number,false)
		var patch := FileAccess.open(path,FileAccess.READ)
		var added := _directory(patch) if patch else {}
		if added.is_empty() or added.format != old.format:
			return 0
		_align(pack)
		var moved: int = pack.get_position()-int(added.base)
		patch.seek(added.base)
		while patch.get_position() < added.start:
			if not pack.store_buffer(patch.get_buffer(mini(1<<22,added.start-patch.get_position()))):
				return 0
			splash.update_stage("Installing update",patch.get_position()*100./added.start)
			await get_tree().process_frame
		for file in added.files:
			var entry: Dictionary = added.files[file]
			if entry.flags & 2: # removed
				files.erase(file)
				continue
			entry.at += moved
			files[file] = entry
	_align(pack)
	var start := pack.get_position()
	pack.store_32(files.size())
	for file in files:
		var entry: Dictionary = files[file]
		var name: PackedByteArray = file.to_utf8_buffer()
		name.resize(ceili(name.size()/4.)*4)
		pack.store_32(name.size())
		pack.store_buffer(name)
		pack.store_64(entry.at-old.base)
		pack.store_64(entry.size)
		pack.store_buffer(entry.md5)
		pack.store_32(entry.flags)
	pack.flush()
	return start if pack.get_error() == OK else 0

func _align(pack: FileAccess) -> void:
	var over := pack.get_position()%64
	if over > 0:
		var gap := PackedByteArray()
		gap.resize(64-over)
		pack.store_buffer(gap)

## The list of files in a Godot pack. Empty when it is not one we understand.
func _directory(pack: FileAccess) -> Dictionary:
	pack.seek(0)
	if pack.get_32() != 0x43504447: # GDPC
		return {}
	var format := pack.get_32()
	pack.seek(20)
	# 2: places count from the start of the files. Anything else, like encryption, is unknown.
	if format not in [3,4] or pack.get_32() != 2:
		return {}
	var base := pack.get_64()
	var start := pack.get_64()
	pack.seek(start)
	var files := {}
	for i in pack.get_32():
		var name := pack.get_buffer(pack.get_32()).get_string_from_utf8()
		files[name] = {"at":pack.get_64()+base,"size":pack.get_64(),"md5":pack.get_buffer(16),"flags":pack.get_32()}
		if files[name].flags & ~2:
			return {}
	return {"format":format,"base":base,"start":start,"files":files} if pack.get_error() == OK else {}

## Empty when all updates are in place, otherwise what went wrong.
func _download(patches: Array) -> String:
	var total := 0.0
	for entry in patches:
		total += entry.size
	if DirAccess.open("user://").get_space_left() < total*1.1 or DirAccess.open(get_node("/root/Updater").program.get_base_dir()).get_space_left() < total*3:
		return "Not enough disk space for the update."
	var done := 0.0
	for entry in patches:
		var target: String = entry.to
		var part := target+".part"
		var http := HTTPRequest.new()
		http.use_threads = true
		http.download_file = part
		add_child(http)
		var result := []
		http.request_completed.connect(func(status: int, code: int, _headers: PackedStringArray, _body: PackedByteArray) -> void: result.assign([status,code]))
		if http.request(feed+entry.from) != OK:
			return "The update could not be downloaded."
		var moved := 0
		var moved_at := Time.get_ticks_msec()
		while result.is_empty() and not skipped:
			if http.get_downloaded_bytes() != moved:
				moved = http.get_downloaded_bytes()
				moved_at = Time.get_ticks_msec()
			elif Time.get_ticks_msec()-moved_at > 20000:
				result.assign([HTTPRequest.RESULT_TIMEOUT,0])
			var now := done+moved
			splash.update_stage("Downloading update   ·   %.0f of %.0f MB" % [now/1e6,ceilf(total/1e6)],now/total*100)
			await get_tree().process_frame
		http.cancel_request()
		http.free()
		if skipped:
			DirAccess.remove_absolute(part)
			return "Skipped."
		if result != [HTTPRequest.RESULT_SUCCESS,200] or FileAccess.get_sha256(part) != entry.sha256:
			DirAccess.remove_absolute(part)
			return "The update could not be downloaded."
		if DirAccess.rename_absolute(part,target) != OK:
			return "The update could not be saved."
		done += entry.size
	return ""

## For versions too old for the updates we keep, for games we cannot change, and
## for an update that failed. That one can be tried again: `retry` is set then.
func _full(required: bool, failed := false) -> bool:
	var choices := {"retry":"Update again"} if failed else {}
	choices["page"] = "Open the download page"
	choices["quit" if required else "play"] = "Quit" if required else "Play this version"
	var text := "This version is too old to play. Please download the game again. Your settings stay." if required else "There is a new version to download. Your settings stay."
	if failed:
		text = "The last update did not start properly. Your settings stay."
	while true:
		match await _ask(text,choices):
			"retry":
				retry = true
				return true
			"page":
				OS.shell_open(SITE+"/#download")
			"play":
				return true
			"quit":
				get_tree().quit()
				return false
	return false

func _ask(text: String, choices: Dictionary) -> String:
	splash.update_stage(text,0)
	for choice in choices:
		_button(choices[choice],choice)
	var answer: String = await pressed
	_clear()
	return answer

func _button(text: String, choice: String) -> void:
	var button := Button.new()
	button.text = text
	button.custom_minimum_size = Vector2(190,42)
	Style.gild(button)
	button.pressed.connect(func() -> void: pressed.emit(choice))
	row.add_child(button)

func _clear() -> void:
	for child in row.get_children():
		child.queue_free()
