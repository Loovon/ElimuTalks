[1mdiff --cc forum/views.py[m
[1mindex 54b7e55,a26c532..0000000[m
[1m--- a/forum/views.py[m
[1m+++ b/forum/views.py[m
[36m@@@ -99,4 -99,4 +99,8 @@@[m [mdef thread_detail(request, slug)[m
                      pass[m
              post.save()[m
              return redirect('thread', slug=slug)[m
[31m -    return render(request, 'forum/thread.html', {'thread': thread, 'post_form': post_form})[m
[32m++<<<<<<< HEAD[m
[32m +    return render(request, 'forum/thread.html', {'thread': thread, 'post_form': post_form})[m
[32m++=======[m
[32m++    return render(request, 'forum/thread.html', {'thread': thread, 'post_form': post_form})[m
[32m++>>>>>>> 6d77360 (changes in)[m
