ALTER TABLE album ADD COLUMN width INTEGER;
ALTER TABLE album ADD COLUMN height INTEGER;

UPDATE album SET width = 915, height = 1200 WHERE file IN (
  'cross_457239792.jpg'
);

UPDATE album SET width = 1200, height = 679 WHERE file IN (
  'darts_457239115.jpg'
);

UPDATE album SET width = 1200, height = 800 WHERE file IN (
  'cross_457239800.jpg',
  'foot_457239639.jpg',
  'foot_457239646.jpg',
  'foot_457239675.jpg',
  'foot_457239684.jpg',
  'imidj_457239021.jpg',
  'imidj_457239024.jpg',
  'imidj_457239034.jpg',
  'imidj_457239054.jpg',
  'tennis_457239141.jpg',
  'tennis_457239151.jpg',
  'tennis_457239162.jpg',
  'tennis_457239176.jpg'
);

UPDATE album SET width = 1200, height = 801 WHERE file IN (
  'fidget_457239196.jpg',
  'fidget_457239229.jpg',
  'vol_457239402.jpg',
  'vol_457239404.jpg',
  'vol_457239441.jpg',
  'vol_457239442.jpg'
);

UPDATE album SET width = 1200, height = 839 WHERE file IN (
  'fidget_457239233.jpg'
);

UPDATE album SET width = 1200, height = 898 WHERE file IN (
  'fidget_457239231.jpg'
);

UPDATE album SET width = 1200, height = 900 WHERE file IN (
  'cross_457239795.jpg',
  'darts_457239101.jpg'
);

UPDATE album SET width = 1200, height = 903 WHERE file IN (
  'darts_457239122.jpg'
);
