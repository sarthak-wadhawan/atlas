"""Local operator-only migration. Copy legacy watchlist to a chosen Supabase user UUID."""
import argparse, uuid
import server

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('user_id',help='User UUID from Supabase Authentication > Users')
    args=parser.parse_args()
    try: user_id=str(uuid.UUID(args.user_id))
    except ValueError: parser.error('Enter a valid user UUID.')
    symbols=server.watchlist_list()
    if not symbols: print('No legacy watchlist entries to copy.');return
    result=server.watchlist_add(symbols,user_id)
    print(f"Copied {len(result['added'])} symbols. Original watchlist is unchanged.")
if __name__=='__main__':main()
