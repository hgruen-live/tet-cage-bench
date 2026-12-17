extends SceneTree

func _initialize():
	var pack := PCKPacker.new()
	var result := pack.pck_start(OS.get_cmdline_user_args()[0])
	for filename in ["project.godot", "main.gd", "main.tscn"]:
		if result == OK:
			result = pack.add_file("res://" + filename, "res://" + filename)
	if result == OK:
		result = pack.flush()
	quit(result)
