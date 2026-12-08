with open(r'C:\AeroForge\src\aeroforge\geometry\models.py', 'r') as f:
    content = f.read()

# Find the __post_init__ or get_properties method and add new properties after coord_units setter
# Add new properties after coord_units setter
old_text = '''    @coord_units.setter
    def coord_units(self, value: str):
        self._coord_units = value

    def get_properties(self) -> Dict[str, float]:
        """Calculate geometric properties."""
        # Compute chord if not set
        if len(self.x_upper) > 1 and len(self.x_lower) > 1:
            chord = float(np.max(np.concatenate([self.x_upper, self.x_lower])) - 
                       np.min(np.concatenate([self.x_upper, self.x_lower]))))
            self.chord_m = chord
        return {
            "chord_m": self.chord_m,
        }'''

new_text = '''    @coord_units.setter
    def coord_units(self, value: str):
        self._coord_units = value

    @property
    def max_thickness_m(self) -> float:
        """Maximum thickness of the airfoil."""
        y_upper = np.asarray(self.y_upper)
        y_lower = np.asarray(self.y_lower)
        thickness = y_upper - y_lower
        return float(np.max(thickness))

    @property
    def max_camber_m(self) -> float:
        """Maximum camber of the airfoil."""
        y_upper = np.asarray(self.y_upper)
        y_lower = np.asarray(self.y_lower)
        camber = (y_upper + y_lower) / 2
        return float(np.max(camber))

    @property
    def max_thickness_camber_ratio(self) -> float:
        """Maximum thickness as a fraction of chord."""
        chord = self.chord_m
        if chord == 0:
            return 0.0
        return self.max_thickness_m / chord

    @property
    def thickness_at_max(self) -> float:
        """Chordwise location of maximum thickness."""
        y_upper = np.asarray(self.y_upper)
        y_lower = np.asarray(self.y_lower)
        thickness = y_upper - y_lower
        idx = int(np.argmax(thickness))
        return float(self.x_upper[idx])

    def get_properties(self) -> Dict[str, float]:
        """Calculate geometric properties."""
        # Compute chord if not set
        if len(self.x_upper) > 1 and len(self.x_lower) > 1:
            chord = float(np.max(np.concatenate([self.x_upper, self.x_lower])) - 
                       np.min(np.concatenate([self.x_upper, self.x_lower]))))
            self.chord_m = chord
        return {
            "chord_m": self.chord_m,
            "max_thickness_m": self.max_thickness_m,
            "max_camber_m": self.max_camber_m,
            "thickness_at_max": self.thickness_at_max,
        }'''

if old_text in content:
    content = content.replace(old_text, new_text)
    with open(r'C:\AeroForge\src\aeroforge\geometry\models.py', 'w') as f:
        f.write(content)
    print('Models.py updated successfully')
else:
    print('Old text not found - checking what exists...')
    # Print the area around coord_units setter
    lines = content.split('\n')
    for i, line in enumerate(lines):
        if 'coord_units' in line or 'get_properties' in line:
            print(f'Line {i+1}: {line!r}')
