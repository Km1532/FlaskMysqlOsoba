CREATE DATABASE IF NOT EXISTS OsobaDB
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE OsobaDB;

CREATE TABLE IF NOT EXISTS osoba (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    meno VARCHAR(100) NOT NULL,
    priezvisko VARCHAR(100) NOT NULL,
    dat_nar DATE NULL,
    vyska DECIMAL(5,1) NULL,
		vaha DECIMAL(5,1) NULL,
    pohlavie ENUM('M', 'Z') NOT NULL DEFAULT 'M'
) CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;	

INSERT INTO osoba (meno, priezvisko, dat_nar, vyska, vaha, pohlavie) VALUES
('Ján', 'Novák', '1998-05-14', 182.5, 81.0, 'M'),
('Peter', 'Kováč', '1995-11-02', 176.0, NULL, 'M'),
('Mária', 'Horváthová', '2000-03-21', 168.5, 58.5, 'Z'),
('Zuzana', 'Králová', NULL, NULL, 62.0, 'Z');
ALTER USER 'root'@'localhost' IDENTIFIED BY '12345';
FLUSH PRIVILEGES;