-- Pour une base mydb existante, avec un compte administrateur.
-- Cette migration élargit le champ sans modifier les comptes ni les résultats.
ALTER TABLE `mydb`.`User`
    MODIFY COLUMN `password` VARCHAR(255) NOT NULL;
