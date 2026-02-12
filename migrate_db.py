#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script de migração do banco de dados
Adiciona os campos:
- additional_directories ao modelo Project
- file_date ao modelo Transcription
"""

import os
import sys
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent))

from app import create_app
from app.models import db
from sqlalchemy import text
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def migrate_database():
    """Migra o banco de dados adicionando novos campos"""
    app = create_app()
    
    with app.app_context():
        try:
            db_type = db.engine.dialect.name
            inspector = db.inspect(db.engine)
            
            # ========== Migração 1: additional_directories na tabela projects ==========
            logger.info("Verificando coluna 'additional_directories' na tabela 'projects'...")
            columns = [col['name'] for col in inspector.get_columns('projects')]
            
            if 'additional_directories' not in columns:
                logger.info("Adicionando coluna 'additional_directories' à tabela 'projects'...")
                
                if db_type == 'sqlite':
                    sql = "ALTER TABLE projects ADD COLUMN additional_directories TEXT DEFAULT '[]'"
                elif db_type == 'postgresql':
                    sql = "ALTER TABLE projects ADD COLUMN additional_directories JSONB DEFAULT '[]'::jsonb"
                else:
                    raise Exception(f"Tipo de banco de dados não suportado: {db_type}")
                
                db.session.execute(text(sql))
                db.session.commit()
                
                logger.info("✅ Coluna 'additional_directories' adicionada com sucesso!")
            else:
                logger.info("✅ Coluna 'additional_directories' já existe.")
            
            # Inicializar valores nulos
            logger.info("Inicializando valores nulos em 'additional_directories'...")
            db.session.execute(
                text("UPDATE projects SET additional_directories = '[]' WHERE additional_directories IS NULL")
            )
            db.session.commit()
            
            # ========== Migração 2: file_date na tabela transcriptions ==========
            logger.info("Verificando coluna 'file_date' na tabela 'transcriptions'...")
            columns = [col['name'] for col in inspector.get_columns('transcriptions')]
            
            if 'file_date' not in columns:
                logger.info("Adicionando coluna 'file_date' à tabela 'transcriptions'...")
                
                if db_type == 'sqlite':
                    sql = "ALTER TABLE transcriptions ADD COLUMN file_date TIMESTAMP"
                elif db_type == 'postgresql':
                    sql = "ALTER TABLE transcriptions ADD COLUMN file_date TIMESTAMP"
                else:
                    raise Exception(f"Tipo de banco de dados não suportado: {db_type}")
                
                db.session.execute(text(sql))
                db.session.commit()
                
                # Criar índice para melhor performance
                logger.info("Criando índice em 'file_date'...")
                db.session.execute(text("CREATE INDEX IF NOT EXISTS ix_transcriptions_file_date ON transcriptions(file_date)"))
                db.session.commit()
                
                logger.info("✅ Coluna 'file_date' e índice adicionados com sucesso!")
            else:
                logger.info("✅ Coluna 'file_date' já existe.")
            
            logger.info("✅ Migração concluída com sucesso!")
            
        except Exception as e:
            logger.error(f"❌ Erro na migração: {str(e)}")
            db.session.rollback()
            raise


if __name__ == '__main__':
    migrate_database()
