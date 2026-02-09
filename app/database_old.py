import sqlite3
from pathlib import Path
from config import DB_PATH, STOPWORDS
from datetime import datetime
import re
from collections import Counter

class Database:
    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self.init_db()

    def get_connection(self):
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """Inicializa o banco de dados"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transcriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT UNIQUE NOT NULL,
                original_filename TEXT NOT NULL,
                text TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                file_size INTEGER,
                duration REAL
            )
        ''')
        
        conn.commit()
        conn.close()

    def add_transcription(self, filename, original_filename, file_size):
        """Adiciona uma nova transcrição ao banco"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                INSERT INTO transcriptions (filename, original_filename, status, file_size)
                VALUES (?, ?, 'processing', ?)
            ''', (filename, original_filename, file_size))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def update_transcription(self, filename, text, status='completed', duration=None):
        """Atualiza uma transcrição com o texto"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE transcriptions 
                SET text = ?, status = ?, updated_at = CURRENT_TIMESTAMP, duration = ?
                WHERE filename = ?
            ''', (text, status, duration, filename))
            conn.commit()
        finally:
            conn.close()

    def get_all_transcriptions(self):
        """Retorna todas as transcrições"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM transcriptions ORDER BY created_at DESC')
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def search_transcriptions(self, query):
        """Busca transcrições por texto"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT * FROM transcriptions 
                WHERE text LIKE ? OR original_filename LIKE ?
                ORDER BY created_at DESC
            ''', (f'%{query}%', f'%{query}%'))
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_transcription_by_filename(self, filename):
        """Retorna uma transcrição específica"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT * FROM transcriptions WHERE filename = ?', (filename,))
            row = cursor.fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def delete_transcription(self, filename):
        """Deleta uma transcrição específica"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM transcriptions WHERE filename = ?', (filename,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def delete_all_transcriptions(self):
        """Deleta todas as transcrições"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('DELETE FROM transcriptions')
            conn.commit()
            return cursor.rowcount
        finally:
            conn.close()

    def search_with_filters(self, query='', min_size=None, max_size=None, 
                           min_duration=None, max_duration=None,
                           date_from=None, date_to=None, status=None):
        """Busca transcrições com filtros avançados"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            sql = 'SELECT * FROM transcriptions WHERE 1=1'
            params = []
            
            if query:
                sql += ' AND (text LIKE ? OR original_filename LIKE ?)'
                params.extend([f'%{query}%', f'%{query}%'])
            
            if min_size is not None:
                sql += ' AND file_size >= ?'
                params.append(min_size)
            
            if max_size is not None:
                sql += ' AND file_size <= ?'
                params.append(max_size)
            
            if min_duration is not None:
                sql += ' AND duration >= ?'
                params.append(min_duration)
            
            if max_duration is not None:
                sql += ' AND duration <= ?'
                params.append(max_duration)
            
            if date_from:
                sql += ' AND created_at >= ?'
                params.append(date_from)
            
            if date_to:
                sql += ' AND created_at <= ?'
                params.append(date_to)
            
            if status:
                sql += ' AND status = ?'
                params.append(status)
            
            sql += ' ORDER BY created_at DESC'
            
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]
        finally:
            conn.close()

    def get_frequent_terms(self, limit=20):
        """Retorna os termos mais frequentes nas transcrições"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT text FROM transcriptions WHERE text IS NOT NULL AND text != ""')
            all_text = ' '.join([row[0] for row in cursor.fetchall()])
            
            # Extrair palavras (apenas letras, mínimo 3 caracteres)
            words = re.findall(r'\b[a-záàâãéèêíìîóòôõúùûç]{3,}\b', all_text.lower())
            
            # Filtrar stopwords
            filtered_words = [w for w in words if w not in STOPWORDS]
            
            # Contar frequência
            word_counts = Counter(filtered_words)
            
            return word_counts.most_common(limit)
        finally:
            conn.close()

    def get_stats(self):
        """Retorna estatísticas gerais"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT 
                    COUNT(*) as total,
                    COUNT(CASE WHEN status = 'completed' THEN 1 END) as completed,
                    COUNT(CASE WHEN status = 'error' THEN 1 END) as errors,
                    COUNT(CASE WHEN status = 'processing' THEN 1 END) as processing,
                    SUM(file_size) as total_size,
                    SUM(duration) as total_duration,
                    AVG(duration) as avg_duration
                FROM transcriptions
            ''')
            row = cursor.fetchone()
            return dict(row) if row else {}
        finally:
            conn.close()

    def reset_status(self, filename):
        """Reseta o status de uma transcrição para reprocessar"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE transcriptions 
                SET status = 'pending', text = NULL, updated_at = CURRENT_TIMESTAMP
                WHERE filename = ?
            ''', (filename,))
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

# Instância global do banco
db = Database()
