from app.classifier import classify, classify_rules, normalize


def test_normalize_turkish():
    assert normalize("KIRICI İŞ Makinesi") == "kirici is makinesi"


def test_wall_breaking_is_high():
    c = classify_rules("Duvar kırılacak", "hilti kullanılacak")
    assert c.noise_level == "HIGH"
    assert c.source == "RULES"
    assert "hilti" in c.reason


def test_socket_is_silent_and_not_blocking():
    c = classify_rules("Priz çalışmıyor")
    assert c.noise_level == "SILENT"
    assert c.blocks_room is False


def test_power_cut_blocks_room():
    c = classify_rules("Elektrik tamamen kesik")
    assert c.blocks_room is True


def test_painting_is_medium():
    assert classify_rules("Duvar boyanacak").noise_level == "MEDIUM"


def test_unknown_is_cautious_medium():
    c = classify_rules("Genel kontrol")
    assert c.noise_level == "MEDIUM"
    assert "Belirsiz" in c.reason


def test_highest_level_wins():
    assert classify_rules("Boya ve matkap ile delme").noise_level == "HIGH"


def test_classify_falls_back_without_key():
    c = classify("Sıra prizleri çalışmıyor", "elektrikçi kontrol edecek")
    assert c.source == "RULES" and c.noise_level == "SILENT"


def test_asphalt_and_machines_high():
    assert classify_rules("Asfalt", "Kampüs Caddesi'nde iş makineleriyle asfalt yenileme.").noise_level == "HIGH"
