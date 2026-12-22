"""
OID Registry Module - Professional vendor detection and OID management
Version 2.0
"""

import re
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum

logger = logging.getLogger("PrinterManager.OID")


# ==============================================================================
# MANUFACTURER ENUM
# ==============================================================================

class Manufacturer(Enum):
    HP = "HP"
    CANON = "Canon"
    XEROX = "Xerox"
    KONICA_MINOLTA = "Konica Minolta"
    BROTHER = "Brother"
    EPSON = "Epson"
    LEXMARK = "Lexmark"
    RICOH = "Ricoh"
    KYOCERA = "Kyocera"
    SAMSUNG = "Samsung"
    SHARP = "Sharp"
    OKI = "OKI"
    TOSHIBA = "Toshiba"
    DELL = "Dell"
    FUJI_XEROX = "Fuji Xerox"
    GENERIC = "Generic"


# ==============================================================================
# OID DATA CLASSES
# ==============================================================================

@dataclass
class OIDDefinition:
    """Single OID definition with metadata"""
    oid: str
    name: str
    description: str = ""
    value_type: str = "string"  # string, integer, counter, gauge
    parser: Optional[str] = None  # Custom parser name
    fallbacks: List[str] = field(default_factory=list)  # Fallback OIDs


@dataclass
class VendorProfile:
    """Complete vendor profile with all OIDs"""
    manufacturer: Manufacturer
    detection_patterns: List[str]
    detection_priority: int = 50  # Higher = checked first
    model_oids: List[OIDDefinition] = field(default_factory=list)
    serial_oids: List[OIDDefinition] = field(default_factory=list)
    status_oids: List[OIDDefinition] = field(default_factory=list)
    page_count_oids: List[OIDDefinition] = field(default_factory=list)
    toner_oids: Dict[str, OIDDefinition] = field(default_factory=dict)
    toner_max_oids: Dict[str, OIDDefinition] = field(default_factory=dict)
    toner_name_oids: Dict[str, OIDDefinition] = field(default_factory=dict)
    extra_oids: Dict[str, OIDDefinition] = field(default_factory=dict)
    
    # Vendor-specific parsing rules
    toner_value_special: Dict[int, int] = field(default_factory=dict)  # Special value mappings


@dataclass
class DetectionResult:
    """Result of vendor detection"""
    manufacturer: Manufacturer
    confidence: float  # 0.0 - 1.0
    matched_pattern: str
    model_hint: Optional[str] = None
    series_hint: Optional[str] = None


# ==============================================================================
# STANDARD MIB OIDs (RFC 3805 - Printer MIB)
# ==============================================================================

class StandardMIB:
    """Standard MIB OIDs that work across most vendors"""
    
    # System MIB (RFC 1213)
    SYS_DESCR = "1.3.6.1.2.1.1.1.0"
    SYS_OBJECT_ID = "1.3.6.1.2.1.1.2.0"
    SYS_NAME = "1.3.6.1.2.1.1.5.0"
    SYS_LOCATION = "1.3.6.1.2.1.1.6.0"
    SYS_CONTACT = "1.3.6.1.2.1.1.4.0"
    SYS_UPTIME = "1.3.6.1.2.1.1.3.0"
    
    # Host Resources MIB (RFC 2790)
    HR_DEVICE_DESCR = "1.3.6.1.2.1.25.3.2.1.3.1"
    HR_DEVICE_STATUS = "1.3.6.1.2.1.25.3.2.1.5.1"
    HR_PRINTER_STATUS = "1.3.6.1.2.1.25.3.5.1.1.1"
    HR_PRINTER_ERROR = "1.3.6.1.2.1.25.3.5.1.2.1"
    
    # Printer MIB (RFC 3805)
    PRT_GENERAL_SERIAL = "1.3.6.1.2.1.43.5.1.1.17.1"
    PRT_GENERAL_RESET = "1.3.6.1.2.1.43.5.1.1.3.1"
    PRT_COVER_STATUS = "1.3.6.1.2.1.43.6.1.1.3.1.1"
    PRT_INPUT_STATUS = "1.3.6.1.2.1.43.8.2.1.11.1.1"
    PRT_OUTPUT_STATUS = "1.3.6.1.2.1.43.9.2.1.7.1.1"
    
    # Marker (page count)
    PRT_MARKER_LIFE_COUNT = "1.3.6.1.2.1.43.10.2.1.4.1.1"
    PRT_MARKER_POWERUP_COUNT = "1.3.6.1.2.1.43.10.2.1.5.1.1"
    
    # Marker Supplies (toner/ink)
    # Base OIDs - need index suffix (.1.x)
    PRT_MARKER_SUPPLIES_CLASS = "1.3.6.1.2.1.43.11.1.1.4"  # 3=consumed, 4=filled
    PRT_MARKER_SUPPLIES_TYPE = "1.3.6.1.2.1.43.11.1.1.5"   # Type enum
    PRT_MARKER_SUPPLIES_DESCR = "1.3.6.1.2.1.43.11.1.1.6"  # Description
    PRT_MARKER_SUPPLIES_UNIT = "1.3.6.1.2.1.43.11.1.1.7"   # Unit enum
    PRT_MARKER_SUPPLIES_MAX = "1.3.6.1.2.1.43.11.1.1.8"    # Max capacity
    PRT_MARKER_SUPPLIES_LEVEL = "1.3.6.1.2.1.43.11.1.1.9"  # Current level
    
    # Marker Colorant
    PRT_MARKER_COLORANT_VALUE = "1.3.6.1.2.1.43.12.1.1.4"  # Color name
    
    # Standard toner indexes (may vary by printer)
    TONER_BLACK_IDX = 1
    TONER_CYAN_IDX = 2
    TONER_MAGENTA_IDX = 3
    TONER_YELLOW_IDX = 4


# ==============================================================================
# VENDOR DETECTION PATTERNS
# ==============================================================================

class VendorDetector:
    """
    Advanced vendor detection from sysDescr with confidence scoring.
    """
    
    # Detection rules: (pattern, manufacturer, confidence, model_extractor)
    DETECTION_RULES: List[Tuple[str, Manufacturer, float, Optional[str]]] = [
        # HP - High confidence
        (r'HP\s+(Color\s+)?LaserJet', Manufacturer.HP, 0.95, r'HP\s+(.+?)(?:\s+Series|\s*$)'),
        (r'Hewlett[\s-]?Packard', Manufacturer.HP, 0.95, None),
        (r'HP\s+(OfficeJet|PageWide|DesignJet)', Manufacturer.HP, 0.95, r'HP\s+(.+?)(?:\s+Series|\s*$)'),
        (r'JETDIRECT', Manufacturer.HP, 0.85, None),
        (r'(?i)hp\s+\w+jet', Manufacturer.HP, 0.90, None),
        
        # Canon
        (r'Canon\s+i(R|mage)', Manufacturer.CANON, 0.95, r'Canon\s+(.+?)(?:\s+Series|\s*$)'),
        (r'Canon\s+(LBP|MF)\d', Manufacturer.CANON, 0.95, r'Canon\s+(.+?)(?:\s*$)'),
        (r'Canon\s+(PIXMA|MAXIFY)', Manufacturer.CANON, 0.90, r'Canon\s+(.+?)(?:\s*$)'),
        (r'(?i)canon', Manufacturer.CANON, 0.80, None),
        
        # Xerox
        (r'Xerox\s+(VersaLink|AltaLink|WorkCentre|Phaser)', Manufacturer.XEROX, 0.95, r'Xerox\s+(.+?)(?:\s*$)'),
        (r'Xerox\s+ColorQube', Manufacturer.XEROX, 0.95, r'Xerox\s+(.+?)(?:\s*$)'),
        (r'(?i)xerox', Manufacturer.XEROX, 0.85, None),
        
        # Konica Minolta
        (r'KONICA\s*MINOLTA\s+bizhub', Manufacturer.KONICA_MINOLTA, 0.95, r'bizhub\s+(.+?)(?:\s*$)'),
        (r'KONICA\s*MINOLTA', Manufacturer.KONICA_MINOLTA, 0.90, None),
        (r'bizhub', Manufacturer.KONICA_MINOLTA, 0.85, r'bizhub\s+(.+?)(?:\s*$)'),
        (r'(?i)konica|minolta', Manufacturer.KONICA_MINOLTA, 0.75, None),
        
        # Brother
        (r'Brother\s+(HL|MFC|DCP)-\w+', Manufacturer.BROTHER, 0.95, r'Brother\s+(.+?)(?:\s*$)'),
        (r'(?i)brother', Manufacturer.BROTHER, 0.85, None),
        
        # Epson
        (r'EPSON\s+(WorkForce|EcoTank|Expression)', Manufacturer.EPSON, 0.95, r'EPSON\s+(.+?)(?:\s*$)'),
        (r'EPSON\s+\w+-\d+', Manufacturer.EPSON, 0.90, r'EPSON\s+(.+?)(?:\s*$)'),
        (r'(?i)epson|seiko', Manufacturer.EPSON, 0.80, None),
        
        # Lexmark
        (r'Lexmark\s+(MS|MX|CS|CX)\d{3}', Manufacturer.LEXMARK, 0.95, r'Lexmark\s+(.+?)(?:\s*$)'),
        (r'Lexmark', Manufacturer.LEXMARK, 0.85, None),
        
        # Ricoh
        (r'RICOH\s+(MP|Aficio|SP)\s*\d', Manufacturer.RICOH, 0.95, r'RICOH\s+(.+?)(?:\s*$)'),
        (r'(?i)ricoh', Manufacturer.RICOH, 0.85, None),
        
        # Kyocera
        (r'KYOCERA\s+(ECOSYS|TASKalfa)', Manufacturer.KYOCERA, 0.95, r'KYOCERA\s+(.+?)(?:\s*$)'),
        (r'KYOCERA\s+FS-\d', Manufacturer.KYOCERA, 0.95, r'KYOCERA\s+(.+?)(?:\s*$)'),
        (r'(?i)kyocera|mita', Manufacturer.KYOCERA, 0.85, None),
        
        # Samsung
        (r'Samsung\s+(CLX|CLP|SCX|ML|Xpress)', Manufacturer.SAMSUNG, 0.95, r'Samsung\s+(.+?)(?:\s*$)'),
        (r'(?i)samsung', Manufacturer.SAMSUNG, 0.85, None),
        
        # Sharp
        (r'SHARP\s+(MX|AR|BP)-\w+', Manufacturer.SHARP, 0.95, r'SHARP\s+(.+?)(?:\s*$)'),
        (r'(?i)sharp', Manufacturer.SHARP, 0.85, None),
        
        # OKI
        (r'OKI\s+(C|MC|B|MB)\d{3}', Manufacturer.OKI, 0.95, r'OKI\s+(.+?)(?:\s*$)'),
        (r'(?i)okidata|oki\s', Manufacturer.OKI, 0.85, None),
        
        # Toshiba
        (r'TOSHIBA\s+e-STUDIO', Manufacturer.TOSHIBA, 0.95, r'e-STUDIO\s+(.+?)(?:\s*$)'),
        (r'(?i)toshiba', Manufacturer.TOSHIBA, 0.85, None),
        
        # Dell
        (r'Dell\s+(Color\s+)?Laser', Manufacturer.DELL, 0.90, r'Dell\s+(.+?)(?:\s*$)'),
        (r'(?i)dell.*printer', Manufacturer.DELL, 0.80, None),
        
        # Fuji Xerox
        (r'FUJI\s*XEROX', Manufacturer.FUJI_XEROX, 0.95, None),
        (r'FX\s+DocuPrint', Manufacturer.FUJI_XEROX, 0.90, None),
    ]
    
    @classmethod
    def detect(cls, sys_descr: str, sys_object_id: str = None) -> DetectionResult:
        """
        Detect manufacturer from sysDescr with confidence score.
        
        Args:
            sys_descr: SNMP sysDescr value
            sys_object_id: SNMP sysObjectID (optional, for additional hints)
        
        Returns:
            DetectionResult with manufacturer, confidence, and hints
        """
        if not sys_descr:
            return DetectionResult(
                manufacturer=Manufacturer.GENERIC,
                confidence=0.0,
                matched_pattern=""
            )
        
        best_match = None
        best_confidence = 0.0
        model_hint = None
        
        for pattern, manufacturer, confidence, model_extractor in cls.DETECTION_RULES:
            match = re.search(pattern, sys_descr, re.IGNORECASE)
            if match and confidence > best_confidence:
                best_match = pattern
                best_confidence = confidence
                
                # Try to extract model
                if model_extractor:
                    model_match = re.search(model_extractor, sys_descr, re.IGNORECASE)
                    if model_match:
                        model_hint = model_match.group(1).strip()
                
                # Early exit on high confidence
                if confidence >= 0.95:
                    break
        
        if best_match:
            # Find the manufacturer for the best match
            for pattern, manufacturer, confidence, _ in cls.DETECTION_RULES:
                if pattern == best_match:
                    logger.debug(f"Detected {manufacturer.value} (confidence: {best_confidence:.0%}) from: {sys_descr[:60]}")
                    return DetectionResult(
                        manufacturer=manufacturer,
                        confidence=best_confidence,
                        matched_pattern=best_match,
                        model_hint=model_hint
                    )
        
        # Check sysObjectID for additional hints
        if sys_object_id:
            oid_detection = cls._detect_from_object_id(sys_object_id)
            if oid_detection:
                return oid_detection
        
        logger.debug(f"No vendor match for: {sys_descr[:60]}")
        return DetectionResult(
            manufacturer=Manufacturer.GENERIC,
            confidence=0.0,
            matched_pattern=""
        )
    
    @classmethod
    def _detect_from_object_id(cls, sys_object_id: str) -> Optional[DetectionResult]:
        """Detect vendor from sysObjectID enterprise prefix"""
        
        ENTERPRISE_PREFIXES = {
            "1.3.6.1.4.1.11": (Manufacturer.HP, 0.90),           # HP
            "1.3.6.1.4.1.1602": (Manufacturer.CANON, 0.90),      # Canon
            "1.3.6.1.4.1.253": (Manufacturer.XEROX, 0.90),       # Xerox
            "1.3.6.1.4.1.18334": (Manufacturer.KONICA_MINOLTA, 0.90),
            "1.3.6.1.4.1.2435": (Manufacturer.BROTHER, 0.90),
            "1.3.6.1.4.1.1248": (Manufacturer.EPSON, 0.90),
            "1.3.6.1.4.1.641": (Manufacturer.LEXMARK, 0.90),
            "1.3.6.1.4.1.367": (Manufacturer.RICOH, 0.90),
            "1.3.6.1.4.1.1347": (Manufacturer.KYOCERA, 0.90),
            "1.3.6.1.4.1.236": (Manufacturer.SAMSUNG, 0.90),
            "1.3.6.1.4.1.2385": (Manufacturer.SHARP, 0.90),
            "1.3.6.1.4.1.2001": (Manufacturer.OKI, 0.90),
        }
        
        for prefix, (manufacturer, confidence) in ENTERPRISE_PREFIXES.items():
            if sys_object_id.startswith(prefix):
                return DetectionResult(
                    manufacturer=manufacturer,
                    confidence=confidence,
                    matched_pattern=f"sysObjectID:{prefix}"
                )
        
        return None


# ==============================================================================
# VENDOR OID PROFILES
# ==============================================================================

class VendorOIDProfiles:
    """
    Complete OID profiles for each vendor.
    Includes primary OIDs and fallbacks.
    """
    
    @classmethod
    def get_profile(cls, manufacturer: Manufacturer) -> VendorProfile:
        """Get complete OID profile for a manufacturer"""
        
        profiles = {
            Manufacturer.HP: cls._hp_profile(),
            Manufacturer.CANON: cls._canon_profile(),
            Manufacturer.XEROX: cls._xerox_profile(),
            Manufacturer.KONICA_MINOLTA: cls._konica_profile(),
            Manufacturer.BROTHER: cls._brother_profile(),
            Manufacturer.EPSON: cls._epson_profile(),
            Manufacturer.LEXMARK: cls._lexmark_profile(),
            Manufacturer.RICOH: cls._ricoh_profile(),
            Manufacturer.KYOCERA: cls._kyocera_profile(),
            Manufacturer.SAMSUNG: cls._samsung_profile(),
            Manufacturer.SHARP: cls._sharp_profile(),
            Manufacturer.OKI: cls._oki_profile(),
            Manufacturer.TOSHIBA: cls._toshiba_profile(),
        }
        
        return profiles.get(manufacturer, cls._generic_profile())
    
    @classmethod
    def _generic_profile(cls) -> VendorProfile:
        """Generic profile using standard MIB OIDs"""
        return VendorProfile(
            manufacturer=Manufacturer.GENERIC,
            detection_patterns=[],
            detection_priority=0,
            model_oids=[
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model", "Device Description"),
                OIDDefinition(StandardMIB.SYS_DESCR, "model_fallback", "System Description"),
            ],
            serial_oids=[
                OIDDefinition(StandardMIB.PRT_GENERAL_SERIAL, "serial", "Serial Number"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Lifetime Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_LEVEL}.1.1", "toner_black", "Black Toner Level"),
                "cyan": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_LEVEL}.1.2", "toner_cyan", "Cyan Toner Level"),
                "magenta": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_LEVEL}.1.3", "toner_magenta", "Magenta Toner Level"),
                "yellow": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_LEVEL}.1.4", "toner_yellow", "Yellow Toner Level"),
            },
            toner_max_oids={
                "black": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_MAX}.1.1", "toner_max_black", "Black Toner Max"),
                "cyan": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_MAX}.1.2", "toner_max_cyan", "Cyan Toner Max"),
                "magenta": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_MAX}.1.3", "toner_max_magenta", "Magenta Toner Max"),
                "yellow": OIDDefinition(f"{StandardMIB.PRT_MARKER_SUPPLIES_MAX}.1.4", "toner_max_yellow", "Yellow Toner Max"),
            },
            toner_value_special={-3: 100, -2: 0, -1: 50}  # Standard special values
        )
    
    @classmethod
    def _hp_profile(cls) -> VendorProfile:
        """HP printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.HP,
            detection_patterns=[r'hp', r'hewlett', r'laserjet', r'officejet'],
            detection_priority=90,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.2.0", "model", "HP Model"),
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model_fallback", "Device Description"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.3.0", "serial", "HP Serial"),
                OIDDefinition(StandardMIB.PRT_GENERAL_SERIAL, "serial_fallback", "Standard Serial"),
            ],
            status_oids=[
                OIDDefinition("1.3.6.1.4.1.11.2.3.9.1.1.3.0", "status", "HP Status"),
                OIDDefinition("1.3.6.1.4.1.11.2.3.9.1.1.2.0", "display", "HP Display Message"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.5.0", "page_count", "HP Page Count"),
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count_fallback", "Standard Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black Toner", 
                                       fallbacks=["1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.2.1.10.1.1"]),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan Toner",
                                      fallbacks=["1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.2.1.10.1.2"]),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta Toner",
                                         fallbacks=["1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.2.1.10.1.3"]),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow Toner",
                                        fallbacks=["1.3.6.1.4.1.11.2.3.9.4.2.1.4.1.2.2.1.10.1.4"]),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            },
            extra_oids={
                "firmware": OIDDefinition("1.3.6.1.4.1.11.2.3.9.4.2.1.1.3.6.0", "firmware", "HP Firmware"),
                "memory": OIDDefinition("1.3.6.1.4.1.11.2.3.9.4.2.1.1.6.0", "memory", "HP Memory"),
            },
            toner_value_special={-3: 100, -2: 0, -1: 50}
        )
    
    @classmethod
    def _canon_profile(cls) -> VendorProfile:
        """Canon printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.CANON,
            detection_patterns=[r'canon', r'imagerunner', r'imageclass'],
            detection_priority=85,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.1602.1.2.1.4.0", "model", "Canon Model"),
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model_fallback", "Device Description"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.1602.1.2.1.8.0", "serial", "Canon Serial"),
            ],
            status_oids=[
                OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.1.0", "status", "Canon Status"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.101", "page_count", "Canon Page Count"),
                OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.108", "page_count_color", "Canon Color Pages"),
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count_fallback", "Standard"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.301", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.302", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.303", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.304", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.311", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.312", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.313", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.4.1.1602.1.11.1.3.1.4.314", "toner_max_yellow", "Yellow Max"),
            },
            extra_oids={
                "firmware": OIDDefinition("1.3.6.1.4.1.1602.1.2.1.9.0", "firmware", "Canon Firmware"),
            }
        )
    
    @classmethod
    def _xerox_profile(cls) -> VendorProfile:
        """Xerox printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.XEROX,
            detection_patterns=[r'xerox', r'phaser', r'workcentre', r'versalink'],
            detection_priority=85,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.253.8.53.3.2.1.3.1", "model", "Xerox Model"),
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model_fallback", "Device Description"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.253.8.53.3.2.1.10.1", "serial", "Xerox Serial"),
            ],
            status_oids=[
                OIDDefinition("1.3.6.1.4.1.253.8.53.3.2.1.2.1", "status", "Xerox Status"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.253.8.53.13.2.1.6.1.20.1", "page_count", "Xerox Page Count"),
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count_fallback", "Standard"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _konica_profile(cls) -> VendorProfile:
        """Konica Minolta printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.KONICA_MINOLTA,
            detection_patterns=[r'konica', r'minolta', r'bizhub'],
            detection_priority=85,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.1.1.1.2", "model", "KM Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.1.2", "serial", "KM Serial"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.8.2", "page_count", "KM Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.9.2", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.10.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.11.2", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.4.1.18334.1.1.1.5.7.2.2.1.5.12.2", "toner_yellow", "Yellow"),
            },
            toner_max_oids={}  # KM returns percentage directly
        )
    
    @classmethod
    def _brother_profile(cls) -> VendorProfile:
        """Brother printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.BROTHER,
            detection_patterns=[r'brother', r'hl-', r'mfc-', r'dcp-'],
            detection_priority=85,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.1.0", "model", "Brother Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.11.0", "serial", "Brother Serial"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.10.0", "page_count", "Brother Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.8.0", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.20.0", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.21.0", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.4.1.2435.2.3.9.4.2.1.5.5.22.0", "toner_yellow", "Yellow"),
            },
            toner_max_oids={}  # Brother returns percentage directly
        )
    
    @classmethod
    def _epson_profile(cls) -> VendorProfile:
        """Epson printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.EPSON,
            detection_patterns=[r'epson', r'workforce', r'ecotank'],
            detection_priority=80,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.1248.1.2.2.1.1.1.2.1", "model", "Epson Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.1248.1.2.2.1.1.1.5.1", "serial", "Epson Serial"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "ink_black", "Black Ink"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "ink_cyan", "Cyan Ink"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "ink_magenta", "Magenta Ink"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "ink_yellow", "Yellow Ink"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "ink_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "ink_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "ink_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "ink_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _lexmark_profile(cls) -> VendorProfile:
        """Lexmark printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.LEXMARK,
            detection_patterns=[r'lexmark'],
            detection_priority=80,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.641.2.1.2.1.3.1", "model", "Lexmark Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.641.2.1.2.1.6.1", "serial", "Lexmark Serial"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _ricoh_profile(cls) -> VendorProfile:
        """Ricoh printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.RICOH,
            detection_patterns=[r'ricoh', r'aficio'],
            detection_priority=80,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.367.3.2.1.2.1.4.0", "model", "Ricoh Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.367.3.2.1.2.1.3.0", "serial", "Ricoh Serial"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.367.3.2.1.2.19.1.0", "page_count", "Ricoh Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _kyocera_profile(cls) -> VendorProfile:
        """Kyocera printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.KYOCERA,
            detection_patterns=[r'kyocera', r'ecosys', r'taskalfa'],
            detection_priority=80,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.1347.43.5.1.1.28.1", "model", "Kyocera Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.1347.43.5.1.1.29.1", "serial", "Kyocera Serial"),
            ],
            page_count_oids=[
                OIDDefinition("1.3.6.1.4.1.1347.43.10.1.1.12.1.1", "page_count", "Kyocera Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _samsung_profile(cls) -> VendorProfile:
        """Samsung printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.SAMSUNG,
            detection_patterns=[r'samsung'],
            detection_priority=80,
            model_oids=[
                OIDDefinition("1.3.6.1.4.1.236.11.5.1.1.1.2.0", "model", "Samsung Model"),
            ],
            serial_oids=[
                OIDDefinition("1.3.6.1.4.1.236.11.5.1.1.1.4.0", "serial", "Samsung Serial"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _sharp_profile(cls) -> VendorProfile:
        """Sharp printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.SHARP,
            detection_patterns=[r'sharp'],
            detection_priority=75,
            model_oids=[
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model", "Model"),
            ],
            serial_oids=[
                OIDDefinition(StandardMIB.PRT_GENERAL_SERIAL, "serial", "Serial"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _oki_profile(cls) -> VendorProfile:
        """OKI printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.OKI,
            detection_patterns=[r'oki'],
            detection_priority=75,
            model_oids=[
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model", "Model"),
            ],
            serial_oids=[
                OIDDefinition(StandardMIB.PRT_GENERAL_SERIAL, "serial", "Serial"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )
    
    @classmethod
    def _toshiba_profile(cls) -> VendorProfile:
        """Toshiba printer OID profile"""
        return VendorProfile(
            manufacturer=Manufacturer.TOSHIBA,
            detection_patterns=[r'toshiba', r'e-studio'],
            detection_priority=75,
            model_oids=[
                OIDDefinition(StandardMIB.HR_DEVICE_DESCR, "model", "Model"),
            ],
            serial_oids=[
                OIDDefinition(StandardMIB.PRT_GENERAL_SERIAL, "serial", "Serial"),
            ],
            page_count_oids=[
                OIDDefinition(StandardMIB.PRT_MARKER_LIFE_COUNT, "page_count", "Page Count"),
            ],
            toner_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.1", "toner_black", "Black"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.2", "toner_cyan", "Cyan"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.3", "toner_magenta", "Magenta"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.9.1.4", "toner_yellow", "Yellow"),
            },
            toner_max_oids={
                "black": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.1", "toner_max_black", "Black Max"),
                "cyan": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.2", "toner_max_cyan", "Cyan Max"),
                "magenta": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.3", "toner_max_magenta", "Magenta Max"),
                "yellow": OIDDefinition("1.3.6.1.2.1.43.11.1.1.8.1.4", "toner_max_yellow", "Yellow Max"),
            }
        )


# ==============================================================================
# OID REGISTRY FACADE
# ==============================================================================

class OIDRegistry:
    """
    Main facade for OID operations.
    Provides easy access to vendor detection and OID profiles.
    """
    
    @staticmethod
    def detect_vendor(sys_descr: str, sys_object_id: str = None) -> DetectionResult:
        """Detect vendor from SNMP sysDescr"""
        return VendorDetector.detect(sys_descr, sys_object_id)
    
    @staticmethod
    def get_profile(manufacturer: Manufacturer) -> VendorProfile:
        """Get OID profile for a manufacturer"""
        return VendorOIDProfiles.get_profile(manufacturer)
    
    @staticmethod
    def get_all_manufacturers() -> List[Manufacturer]:
        """Get list of all supported manufacturers"""
        return list(Manufacturer)
    
    @staticmethod
    def get_standard_oids() -> Dict[str, str]:
        """Get standard MIB OIDs"""
        return {
            'sys_descr': StandardMIB.SYS_DESCR,
            'sys_name': StandardMIB.SYS_NAME,
            'sys_object_id': StandardMIB.SYS_OBJECT_ID,
            'device_descr': StandardMIB.HR_DEVICE_DESCR,
            'serial': StandardMIB.PRT_GENERAL_SERIAL,
            'page_count': StandardMIB.PRT_MARKER_LIFE_COUNT,
        }