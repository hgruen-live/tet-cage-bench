// Bit 23 selects a page descriptor. Its vertex address holds a template row index.
uint rt_page_index(uint idx) {
	return (idx & 0x800000u) == 0u ? idx : ((idx & 0x7fffffu) >> 6u);
}

GeometryData rt_geometry(uint idx) {
	GeometryData page = geometries[rt_page_index(idx)];
	if ((idx & 0x800000u) == 0u) {
		return page;
	}
	GeometryData g = geometries[uint(page.vertex_address) + (idx & 63u)];
	g.flags |= page.flags;
	g.layers = page.layers;
	g.instance_uniforms_ofs = page.instance_uniforms_ofs;
	if (page.instance_data_address != uint64_t(0)) {
		g.instance_data_address = page.instance_data_address;
		g.instance_data_layout = page.instance_data_layout;
	}
	g.material_index = page.material_index;
	g.material_flags = page.material_flags;
	return g;
}

// Per-entry material access. Include right after geometries[] and materials[] are declared;
// every read of materials[] goes through these.

// Material of the TLAS geometry entry p_geometry_idx, with the entry's flags and instance transparency applied.
MaterialData rt_entry_material(uint p_geometry_idx) {
	const uint material_index = geometries[rt_page_index(p_geometry_idx)].material_index;
	MaterialData mat = materials[material_index & RT_MATERIAL_INDEX_MASK];
	mat.albedo_texture |= material_index & ~RT_MATERIAL_INDEX_MASK;
	mat.flags |= geometries[rt_page_index(p_geometry_idx)].material_flags;
	return mat;
}

// RT_MAT_FLAG_* of the TLAS geometry entry p_geometry_idx.
uint rt_entry_material_flags(uint p_geometry_idx) {
	return materials[geometries[rt_page_index(p_geometry_idx)].material_index & RT_MATERIAL_INDEX_MASK].flags | geometries[rt_page_index(p_geometry_idx)].material_flags;
}
