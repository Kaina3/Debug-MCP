def process_data(data_list):
    """
    数値のリストを処理し、各種計算を行う関数。
    - 偶数は2倍して合計に加算
    - 奇数はそのまま合計に加算
    - 3の倍数であれば、その数値の二乗を `special_squares` リストに追加
    """
    total = 0
    special_squares = []
    processed_items = 0

    print("処理を開始します...")

    for i, num in enumerate(data_list):
        print(f"--- ループ {i+1}回目: 処理対象 = {num} ---")
        
        # 偶数か奇数かで処理を分岐
        if num % 2 == 0:
            # LLM用Breakpoint候補1: 偶数の時の処理
            print(f"{num}は偶数です。")
            addition = num * 2
            total += addition
        else:
            # LLM用Breakpoint候補2: 奇数の時の処理
            print(f"{num}は奇数です。")
            addition = num
            total += addition

        # 3の倍数かどうかの追加条件
        if num % 3 == 0 and num != 0:
            # LLM用Breakpoint候補3: リストに要素が追加される直前
            print(f"{num}は3の倍数です。")
            square = num ** 2
            special_squares.append(square)

        processed_items += 1
        
        # LLM用Breakpoint候補4: 各ループの最後に変数の状態を確認
        print(f"現在の合計: {total}, 特別な二乗リスト: {special_squares}")

    print("全ての処理が完了しました。")
    return total, special_squares, processed_items

if __name__ == "__main__":
    input_numbers = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    
    # 関数の実行
    final_total, squares, items_count = process_data(input_numbers)

    print("\n--- 最終結果 ---")
    print(f"最終合計値: {final_total}")
    print(f"特別な二乗のリスト: {squares}")
    print(f"処理したアイテム数: {items_count}")