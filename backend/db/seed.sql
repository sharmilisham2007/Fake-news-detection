-- Starter trusted, fact-checker, news, and satire sources (dev seed)
INSERT INTO sources (name, domain, category, language, reliability_weight, justification, enabled)
VALUES
    ('PIB Fact Check', 'factcheck.pib.gov.in', 'official', 'multi', 0.95, 'Official Government of India Press Information Bureau fact-checking unit.', true),
    ('Alt News', 'altnews.in', 'fact_checker', 'multi', 0.90, 'IFCN-certified independent fact-checking organization covering India.', true),
    ('BOOM Live', 'boomlive.in', 'fact_checker', 'multi', 0.90, 'IFCN-certified fact-checking publication covering English and Indian languages.', true),
    ('YouTurn Tamil', 'youturn.in', 'fact_checker', 'ta', 0.88, 'Dedicated Tamil-language fact-checking platform.', true),
    ('The Hindu', 'thehindu.com', 'news', 'en', 0.88, 'Established English daily with editorial verification standards.', true),
    ('BBC Tamil', 'bbc.com/tamil', 'news', 'ta', 0.88, 'International public broadcaster Tamil news service.', true),
    ('The Onion', 'theonion.com', 'satire', 'en', 0.00, 'Well-known satirical publication; tagged as Satire, never factual evidence.', true)
ON CONFLICT (domain) DO NOTHING;
