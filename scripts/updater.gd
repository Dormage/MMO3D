extends Node
## Loads downloaded updates over the installed game. This has to be the first
## autoload, so that nothing else has been read yet.
##
## It runs before any update is loaded, so changing it takes a program update (see
## update_check.gd). Keep it small. Checking for updates and downloading them is in
## update_check.gd, which updates can change.
const VERSION := "res://data/client_version.json"
const FOLDER := "user://updates/"
const STATE := FOLDER+"state.json"
## Starts an update gets to reach the login screen before it is taken off again.
const TRIES := 3
## Where a Godot pack says at which byte its list of files starts.
const DIRECTORY := 32
var build := 0
## Only exported games update. A checkout is updated with git.
var enabled := false
## The version of the installed files, without the updates in FOLDER.
var installed := 0
## Read once: on Linux this changes when the file is renamed.
var program := OS.get_executable_path()
## "undo" is there from installing a program update until it proves to work.
var state := {"proven": 0, "tries": 0, "bad": 0, "undo": {}}
var restarting := false

func _init() -> void:
	build = _version()
	enabled = OS.has_feature("template") and not "--no-updates" in OS.get_cmdline_user_args()
	if not enabled:
		return
	DirAccess.make_dir_recursive_absolute(FOLDER)
	var saved: Variant = JSON.parse_string(FileAccess.get_file_as_string(STATE)) if FileAccess.file_exists(STATE) else null
	if saved is Dictionary:
		state.merge(saved,true)
	installed = build
	var last := installed
	while FileAccess.file_exists(patch(last+1)):
		last += 1
	if last > int(state.proven) and (last > installed or state.undo):
		state.tries = int(state.tries)+1
		if state.tries > TRIES:
			state.bad = last
			state.tries = 0
			if state.undo:
				_undo()
				return
			last = maxi(installed,int(state.proven))
		save()
	var working := installed
	for number in range(installed+1,last+1):
		if not ProjectSettings.load_resource_pack(patch(number),true):
			break
		working = number
	build = working
	# What the installed game already has, what failed and unfinished downloads.
	for file in DirAccess.get_files_at(FOLDER):
		var number := file.get_basename().to_int()
		var wanted: bool = file.ends_with(".pck") and number <= working and (number > installed or state.undo)
		if not wanted and file != STATE.get_file():
			DirAccess.remove_absolute(FOLDER+file)
	print("CLIENT_BUILD ",build," installed ",installed)

func _enter_tree() -> void:
	if restarting:
		get_tree().quit()

## Puts the program and game files back to before the last program update.
func _undo() -> void:
	if state.undo.program:
		swap(program,".old",".new")
	var pack := FileAccess.open(pack_path(),FileAccess.READ_WRITE)
	if pack:
		pack.seek(DIRECTORY)
		pack.store_64(int(state.undo.directory))
		pack.close()
	state.undo = {}
	save()
	restart([])

func pack_path() -> String:
	return program.get_basename()+".pck"

func restart(extra: PackedStringArray) -> void:
	enabled = false
	restarting = true
	OS.create_process(program,OS.get_cmdline_args()+PackedStringArray(["--"])+OS.get_cmdline_user_args()+extra)
	if is_inside_tree():
		get_tree().quit()

## Puts another program in place of this one. Every system lets a running program
## be renamed, but Windows does not let it be deleted.
static func swap(path: String, incoming: String, outgoing: String) -> bool:
	if FileAccess.file_exists(path+outgoing) and DirAccess.remove_absolute(path+outgoing) != OK:
		return false
	if not FileAccess.file_exists(path+incoming) or DirAccess.rename_absolute(path,path+outgoing) != OK:
		return false
	if DirAccess.rename_absolute(path+incoming,path) != OK:
		DirAccess.rename_absolute(path+outgoing,path)
		return false
	return true

static func patch(number: int) -> String:
	return FOLDER+"%d.pck" % number

static func _version() -> int:
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(VERSION))
	return int(data.build) if data is Dictionary else 0

## The game reached the login screen, so this version works.
func proven() -> void:
	if not enabled:
		return
	if int(state.proven) != build or int(state.tries) > 0 or state.undo:
		state.proven = build
		state.tries = 0
		state.undo = {}
		save()
	for rest in [".old",".new"]:
		if FileAccess.file_exists(program+rest):
			DirAccess.remove_absolute(program+rest)

func save() -> void:
	var file := FileAccess.open(STATE,FileAccess.WRITE)
	if file:
		file.store_string(JSON.stringify(state))
