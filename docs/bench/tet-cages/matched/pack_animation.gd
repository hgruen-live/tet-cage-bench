extends SceneTree

func _initialize():
	var pack := PCKPacker.new()
	var result := pack.pck_start(OS.get_cmdline_user_args()[0])
	for filename in ["project.godot", "main.gd", "main.tscn"]:
		if result == OK:
			result = pack.add_file("res://" + filename, "res://" + filename)
	if result == OK:
		var file := FileAccess.open("user://empty-classes.cfg",FileAccess.WRITE)
		file.store_line("list=[]")
		file.close()
		result = pack.add_file("res://.godot/global_script_class_cache.cfg","user://empty-classes.cfg")
	if result == OK:
		result = pack.flush()
	quit(result)
