"""Categorized scientific & engineering unit converter powered by a lazy, shared Pint registry."""

from __future__ import annotations

from typing import Any


class UnitConverterEngine:
    """Categorized scientific & engineering unit converter powered by Pint."""

    _shared_ureg: Any = None

    CATEGORIES: dict[str, list[tuple[str, str]]] = {
        "Length": [
            ("Meter (m)", "meter"), ("Kilometer (km)", "kilometer"), ("Centimeter (cm)", "centimeter"),
            ("Millimeter (mm)", "millimeter"), ("Micrometer (µm)", "micrometer"), ("Nanometer (nm)", "nanometer"),
            ("Inch (in)", "inch"), ("Foot (ft)", "foot"), ("Yard (yd)", "yard"),
            ("Mile (mi)", "mile"), ("Nautical Mile (nmi)", "nautical_mile"), ("Mil / Thou (mil)", "mil"),
        ],
        "Area": [
            ("Square Meter (m²)", "meter**2"), ("Square Kilometer (km²)", "kilometer**2"),
            ("Square Centimeter (cm²)", "centimeter**2"), ("Square Millimeter (mm²)", "millimeter**2"),
            ("Hectare (ha)", "hectare"), ("Acre (ac)", "acre"),
            ("Square Foot (ft²)", "foot**2"), ("Square Inch (in²)", "inch**2"), ("Square Mile (mi²)", "mile**2"),
        ],
        "Volume": [
            ("Cubic Meter (m³)", "meter**3"), ("Liter (L)", "liter"), ("Milliliter (mL)", "milliliter"),
            ("Cubic Centimeter (cm³)", "centimeter**3"), ("US Gallon (gal)", "gallon"), ("US Quart (qt)", "quart"),
            ("US Fluid Ounce (fl oz)", "fluid_ounce"), ("Cubic Foot (ft³)", "foot**3"), ("Cubic Inch (in³)", "inch**3"),
        ],
        "Mass": [
            ("Kilogram (kg)", "kilogram"), ("Gram (g)", "gram"), ("Milligram (mg)", "milligram"),
            ("Microgram (µg)", "microgram"), ("Metric Ton (t)", "metric_ton"),
            ("Pound (lb)", "pound"), ("Ounce (oz)", "ounce"), ("Atomic Mass Unit (u)", "atomic_mass_unit"),
        ],
        "Temperature": [
            ("Celsius (°C)", "degC"), ("Fahrenheit (°F)", "degF"), ("Kelvin (K)", "kelvin"), ("Rankine (°R)", "degR"),
        ],
        "Speed": [
            ("Meter/sec (m/s)", "meter / second"), ("Kilometer/hr (km/h)", "kilometer / hour"),
            ("Mile/hr (mph)", "mile / hour"), ("Foot/sec (ft/s)", "foot / second"),
            ("Knot (kn)", "knot"), ("Speed of Light (c)", "speed_of_light"),
        ],
        "Pressure": [
            ("Pascal (Pa)", "pascal"), ("Kilopascal (kPa)", "kilopascal"), ("Megapascal (MPa)", "megapascal"),
            ("Bar (bar)", "bar"), ("Millibar (mbar)", "millibar"), ("Atmosphere (atm)", "atmosphere"),
            ("PSI (psi)", "psi"), ("Torr / mmHg", "torr"),
        ],
        "Energy": [
            ("Joule (J)", "joule"), ("Kilojoule (kJ)", "kilojoule"), ("Megajoule (MJ)", "megajoule"),
            ("Calorie (cal)", "calorie"), ("Kilocalorie (kcal)", "kilocalorie"),
            ("Watt-hour (Wh)", "watt_hour"), ("Kilowatt-hour (kWh)", "kilowatt_hour"),
            ("Electronvolt (eV)", "electron_volt"), ("BTU (BTU)", "BTU"),
        ],
        "Power": [
            ("Watt (W)", "watt"), ("Milliwatt (mW)", "milliwatt"), ("Kilowatt (kW)", "kilowatt"),
            ("Megawatt (MW)", "megawatt"), ("Horsepower (hp)", "horsepower"), ("BTU/hour", "BTU / hour"),
        ],
        "Time": [
            ("Second (s)", "second"), ("Millisecond (ms)", "millisecond"), ("Microsecond (µs)", "microsecond"),
            ("Nanosecond (ns)", "nanosecond"), ("Minute (min)", "minute"), ("Hour (h)", "hour"),
            ("Day (d)", "day"), ("Week (wk)", "week"), ("Year (yr)", "year"),
        ],
        "Force": [
            ("Newton (N)", "newton"), ("Kilonewton (kN)", "kilonewton"), ("Dyne (dyn)", "dyne"),
            ("Pound-force (lbf)", "pound_force"), ("Kilogram-force (kgf)", "kilogram_force"),
        ],
        "Frequency": [
            ("Hertz (Hz)", "hertz"), ("Kilohertz (kHz)", "kilohertz"), ("Megahertz (MHz)", "megahertz"),
            ("Gigahertz (GHz)", "gigahertz"), ("RPM (rpm)", "rpm"), ("rad/s", "radian / second"),
        ],
        "Angle": [
            ("Degree (°)", "degree"), ("Radian (rad)", "radian"), ("Gradian (grad)", "gradian"),
            ("Arcminute (')", "arcminute"), ("Arcsecond (\")", "arcsecond"), ("Revolution (rev)", "turn"),
        ],
        "Electrical": [
            ("Volt (V)", "volt"), ("Millivolt (mV)", "millivolt"), ("Kilovolt (kV)", "kilovolt"),
            ("Ampere (A)", "ampere"), ("Milliampere (mA)", "milliampere"), ("Microampere (µA)", "microampere"),
            ("Ohm (Ω)", "ohm"), ("Kilohm (kΩ)", "kilohm"), ("Megohm (MΩ)", "megohm"),
            ("Farad (F)", "farad"), ("Microfarad (µF)", "microfarad"), ("Nanofarad (nF)", "nanofarad"), ("Picofarad (pF)", "picofarad"),
            ("Henry (H)", "henry"), ("Millihenry (mH)", "millihenry"), ("Microhenry (µH)", "microhenry"),
            ("Coulomb (C)", "coulomb"), ("Milliamp-hour (mAh)", "milliampere * hour"),
            ("Tesla (T)", "tesla"), ("Gauss (G)", "gauss"), ("Siemens (S)", "siemens"),
        ],
        "Digital Data": [
            ("Bit (b)", "bit"), ("Byte (B)", "byte"),
            ("Kilobyte (KB, 10³)", "kilobyte"), ("Megabyte (MB, 10⁶)", "megabyte"),
            ("Gigabyte (GB, 10⁹)", "gigabyte"), ("Terabyte (TB, 10¹²)", "terabyte"),
            ("Kibibyte (KiB, 2¹⁰)", "kibibyte"), ("Mebibyte (MiB, 2²⁰)", "mebibyte"),
            ("Gibibyte (GiB, 2³⁰)", "gibibyte"), ("Tebibyte (TiB, 2⁴⁰)", "tebibyte"),
        ],
    }

    @property
    def ureg(self) -> Any:
        """Lazily initialize and share a single Pint UnitRegistry to keep app startup fast."""
        if UnitConverterEngine._shared_ureg is None:
            import pint

            UnitConverterEngine._shared_ureg = pint.UnitRegistry()
        return UnitConverterEngine._shared_ureg

    def categories(self) -> list[str]:
        return list(self.CATEGORIES.keys())

    def units_for_category(self, category: str) -> list[tuple[str, str]]:
        return self.CATEGORIES.get(category, [])

    def convert(self, value: float, src_unit: str, dst_unit: str) -> tuple[bool, float, str]:
        import pint

        try:
            q = self.ureg.Quantity(value, src_unit)
            converted = q.to(dst_unit)
            return True, float(converted.magnitude), f"{converted.magnitude:.10g} {converted.units:~P}"
        except pint.DimensionalityError:
            return False, 0.0, f"Dimension Error: Cannot convert '{src_unit}' to '{dst_unit}'."
        except Exception as exc:
            return False, 0.0, f"Conversion Error: {exc}"
