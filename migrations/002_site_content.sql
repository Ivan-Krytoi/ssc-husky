DELETE FROM partners WHERE slug NOT IN ('inueco', 'assk', 'urk');

UPDATE leaders SET photo = 'vasiliev-portrait.jpg' WHERE slug = 'vasiliev';
UPDATE leaders SET photo = 'komissarova-portrait.jpg' WHERE slug = 'komissarova';

DELETE FROM album WHERE cat = 'team';

DELETE FROM disciplines WHERE slug NOT IN ('volleyball', 'football', 'basket5x5', 'basket3x3', 'gym');

INSERT INTO disciplines (slug, name, icon, description, schedule_note, sort) VALUES
  ('basket5x5', 'Баскетбол 5×5', 'basketball', 'Командная игра в формате пять на пять.', NULL, 3),
  ('gym', 'Тренажерный зал', 'dumbbell', 'Занятия на тренажёрах и силовая подготовка.', NULL, 5)
ON CONFLICT (slug) DO NOTHING;

UPDATE disciplines
SET sort = CASE slug
    WHEN 'volleyball' THEN 1
    WHEN 'football' THEN 2
    WHEN 'basket5x5' THEN 3
    WHEN 'basket3x3' THEN 4
    WHEN 'gym' THEN 5
END
WHERE slug IN ('volleyball', 'football', 'basket5x5', 'basket3x3', 'gym');

UPDATE stats SET value = (SELECT COUNT(*) FROM disciplines) WHERE key = 'disciplines';
